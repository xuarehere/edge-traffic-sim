import os
import sys
import numpy as np
if 'SUMO_HOME' in os.environ:
    tools = os.path.join(os.environ['SUMO_HOME'], 'tools')
    sys.path.append(tools)
else:
    sys.exit("please declare environment variable 'SUMO_HOME'")

from sumolib import checkBinary # noqa
import traci # noqa
from Environment.signal_agent import SignalAgent
from Environment.platoon_agent import Platoon_System
import gymnasium as gym
import sumolib
from ray.rllib.env import MultiAgentEnv
import csv
from Environment.network_information import sa_get_relevant_agent,read_signal_id


relevant_ss_set,relevant_sp_num=sa_get_relevant_agent()

class SignalPlatoonEnv(MultiAgentEnv):
    def __init__(self,scenario,net_file, route_file, add_file,cfg_file,output_dir, pre_training=False, use_gui=True, direct_start=True,random_signal=False,random_platoon=False, central_critic=False,
                 reward_shaping=False, shaping_gamma=0.99, shaping_weight=1.0,
                 signal_reward_scale=1.0, normalize_global_state=False):
        self.scenario =scenario # signal_platoon, signal, platoon
        self.output_dir=output_dir
        self.pre_training=pre_training
        # V2: 是否启用集中式 critic（仅 signal_platoon 场景有意义）。
        # 启用后每个智能体观测 Dict 增加固定维度的 'global' 字段。
        self.central_critic = central_critic and scenario == 'signal_platoon'
        # C: 车队稀疏终止奖励的 potential-based reward shaping（仅对含车队的场景有意义）。
        # 每步给车队加 shaping = gamma*Φ(s') - Φ(s)，Φ 取归一化车速（鼓励维持速度→降旅行时间）。
        # potential-based shaping 不改变最优策略（理论保证），仅作为稠密信号加速收敛；
        # 不改变观测空间，故评估时无需开启、checkpoint 仍兼容。
        self.reward_shaping = reward_shaping and (scenario in ('signal_platoon', 'platoon') or pre_training)
        self.shaping_gamma = shaping_gamma
        self.shaping_weight = shaping_weight
        if signal_reward_scale <= 0:
            raise ValueError("signal_reward_scale must be positive")
        # V2 稳定化：信号 reward 可按常数缩放后交给 RLlib，降低 value target 的平方误差量级。
        # env_metrics.csv 中仍记录未缩放的 raw signal reward，便于和旧实验/真实指标对齐。
        self.signal_reward_scale = float(signal_reward_scale)
        # V2 稳定化：集中式 critic 的 global 输入可做量纲归一化，避免距离/排队/相位编号混在
        # 不同尺度上直接回归 value。
        self.normalize_global_state = normalize_global_state
        self._net= net_file
        self._route= route_file
        self._add=add_file
        self._cfg= cfg_file
        self.use_gui= use_gui
        self.direct_start = direct_start
        self.random_signal=random_signal
        self.random_platoon=random_platoon
        self.current_episode = 0
        self.control_interval = 5

        self.warmup_time = 200
        self.cur_sec = self.warmup_time
        self.temp =0
        self.episode_length_sec = 600+self.warmup_time


        self.obs_signal_size = 6 #12
        self.ac_signal_size = 3
        self.nearest_platoon_number = 3

        self.obs_platoon_size =5
        self.max_platoon_size = 10  # max platoon size=10

        self.ac_platooon_size = 5
        self.PA_num = 100

        self.distance_threshold=2
        self.timeheadway_threshold=2
        self.ave_signal_agent_reward = []
        self.ave_platoon_agent_reward = []

        self.platoon_system=Platoon_System(self.PA_num,self.max_platoon_size,self.distance_threshold,self.timeheadway_threshold,self.control_interval)

        if self.use_gui:
            self._sumo_binary = sumolib.checkBinary('sumo-gui')
        else:
            self._sumo_binary = sumolib.checkBinary('sumo')

        self._agent_ids=self.init_agents()

        # 全局状态维度（固定）：所有信号灯局部观测拼接 + 车队 mean/max 双通道池化
        # + [活跃车队数归一化, 仿真时间归一化]。维度与车队数量无关，满足集中式 critic 的定长要求。
        self.global_state_dim = (
            len(self.signal_agent_ids) * self.obs_signal_size
            + 2 * self.obs_platoon_size
            + 2
        )

        self._obs_space_in_preferred_format = True
        self._action_space_in_preferred_format = True
        self.observation_space, self.action_space=self.init_space()
        self.input_dim_dict,self.shared_input_dim_dict=self.init_input_dim_dict()

        self.terminateds = set()
        self.truncateds = set()
        super().__init__()

    def _new_platoon_uid(self, slot_id):
        """为某个车队 slot 开启一段新生命周期，返回全局唯一的 agent id。

        命名仍以 'platoon' 前缀开头（如 'platoon0_l3'），这样 policy_mapping_fn
        只需按前缀映射到 'platoon' 策略即可。死亡后该 uid 不再复用，杜绝 RLlib
        遇到“已 terminated 的 agent 又复活”而导致轨迹错位、GAE 形状不匹配。
        """
        life = self._platoon_life.get(slot_id, -1) + 1
        self._platoon_life[slot_id] = life
        uid = "%s_l%d" % (slot_id, life)
        self._platoon_uid[slot_id] = uid
        self._uid_to_slot[uid] = slot_id   # 反向映射：动作下发时 uid -> slot
        return uid

    def _compute_global_state(self, signal_local, platoon_local_list):
        """构造定长全局状态向量（集中式 critic 输入）。

        signal_local: dict[signal_id -> 局部观测向量]
        platoon_local_list: list[活跃车队的局部观测向量]
        """
        parts = []
        signal_scale = np.full(self.obs_signal_size, 100.0, dtype=np.float32)
        platoon_scale = np.array([500.0, 10.0, 20.0, 5.0, 5.0], dtype=np.float32)

        for sid in sorted(self.signal_agent_ids):
            v = signal_local.get(sid)
            if v is None:
                v = np.zeros(self.obs_signal_size, dtype=np.float32)
            v = np.asarray(v, dtype=np.float32).reshape(-1)
            if self.normalize_global_state:
                v = v / signal_scale
            parts.append(v)

        if platoon_local_list:
            stacked = np.stack([np.asarray(p, dtype=np.float32).reshape(-1)
                                for p in platoon_local_list])
            if self.normalize_global_state:
                stacked = stacked / platoon_scale
            mean_pool = stacked.mean(axis=0)
            max_pool = stacked.max(axis=0)
            n_active = len(platoon_local_list)
        else:
            mean_pool = np.zeros(self.obs_platoon_size, dtype=np.float32)
            max_pool = np.zeros(self.obs_platoon_size, dtype=np.float32)
            n_active = 0
        parts.append(mean_pool)
        parts.append(max_pool)

        denom = max(self.episode_length_sec - self.warmup_time, 1)
        time_norm = (self.cur_sec - self.warmup_time) / denom
        parts.append(np.array([n_active / float(self.PA_num), time_norm],
                              dtype=np.float32))
        return np.concatenate(parts).astype(np.float32)

    def _inject_global(self, obs, global_vec):
        """把同一份 global 向量写入所有智能体的观测 Dict（执行时 actor 不读取该字段）。"""
        for agent_id in obs:
            obs[agent_id]["global"] = global_vec.copy()

    def close(self):
        """worker 停止 / 环境销毁时关闭 SUMO 进程。
        traci.load 复用模式下每个 worker 只有一个常驻 SUMO 进程，这里负责收尾，
        避免批量串行跑（V1→V2）时上一个 SUMO 残留占用端口。"""
        try:
            if getattr(self, 'temp', 0) == 1:
                traci.close()
                self.temp = 0
        except Exception:
            pass

    def reset(self, *,seed=None, options=None):
        # SUMO 启动/重载参数（不含二进制名，供 traci.load 复用）
        sumo_args = ['-n', self._net,
                     '-r', self._route,
                     '--additional-files', self._add,
                     '--quit-on-end',
                     "--collision.action", "none",
                     '--waiting-time-memory', '10000',
                     '--no-step-log',
                     '--no-warnings']
        # 训练不传 seed 时保持原来的随机行为；统一评估传入固定 seed，确保不同
        # checkpoint 经历完全相同的 SUMO 随机交通 realization。
        if seed is None:
            sumo_args.append('--random')
        else:
            sumo_args.extend(['--seed', str(int(seed))])

        if self.temp == 1:
            # 复用已运行的 SUMO 进程，仅重载仿真（reload），不重启进程：
            # 比 close()+start() 快很多，并消除每个 episode 重启进程导致的端口重连 Retrying。
            # 仍带 --random，每个 episode 初始条件重新随机，训练分布与原来等价。
            self.cur_sec = self.warmup_time
            traci.load(sumo_args)
        else:
            # 首个 episode：进程尚未启动，正常 start（带二进制名）。
            traci.start([self._sumo_binary] + sumo_args)
        self.temp = 1

        if self.scenario=='signal_platoon' or self.scenario=='platoon' or self.pre_training:
            self.platoon_system.reset()

        self.current_episode += 1

        traci.simulation.step(time=self.warmup_time)

        self.ave_signal_agent_reward = []
        self.ave_platoon_agent_reward = []
        self.reset_info()
        obs_platoon = {}
        obs_signal = {}

        # 唯一生命周期 ID 机制的状态：slot_id -> 当前 uid / 历史生命周期计数 / uid -> slot 反向映射
        self._platoon_uid = {}
        self._platoon_life = {}
        self._uid_to_slot = {}
        # C: 每个车队 slot 上一帧的势函数值 Φ(s)，用于 shaping = gamma*Φ(s')-Φ(s)。
        # slot 死亡后清除，复用时从无前值开始（首帧不加 shaping，保证 telescoping 起点干净）。
        self._platoon_prev_phi = {}
        # 仅 platoon 单独场景在 reset 发车队占位观测（否则 reset 无任何 agent，RLlib 会报错）。
        # signal_platoon 场景由信号智能体提供 reset 观测；车队一律等真正出生时再以“首帧”加入
        # （首帧只发 obs 不发 reward）。这样避免“reset 占位 + 中途出现”被 RLlib 当作重复 init、
        # 多记一帧 reward，导致 GAE 形状不匹配 (T,) vs (T-1,)。
        if self.scenario == 'platoon':
            obs_platoon_each={"local":np.array([-1]*self.obs_platoon_size, dtype=np.float32)}
            for slot_id in self.platoon_agent_ids:
                uid = self._new_platoon_uid(slot_id)
                # 每个智能体使用独立副本，避免共享同一 dict 对象
                obs_platoon[uid] = {k: v.copy() for k, v in obs_platoon_each.items()}

        if self.scenario=='signal_platoon' or self.scenario=='signal':
            for agent_id in self.signal_agent_ids:
                obs_signal[agent_id]={"local":np.array([0]*self.obs_signal_size, dtype=np.float32)}
                for relevant_SA_id in relevant_ss_set[agent_id]:
                    obs_signal[agent_id][relevant_SA_id] = np.array([0]*self.obs_signal_size, dtype=np.float32)
                if self.scenario == "signal_platoon" or self.pre_training:
                    for i in range(self.nearest_platoon_number):
                        obs_signal[agent_id]["platoon%d"%i]=np.array([-1]*self.obs_platoon_size, dtype=np.float32)

        if self.scenario == 'signal_platoon':
            obs= {**obs_signal, **obs_platoon}
        elif self.scenario=='signal':
            obs={**obs_signal}
        else:
            obs={**obs_platoon}

        if self.central_critic:
            # reset 时无活跃车队，信号灯局部观测取 0 占位
            signal_local = {sid: np.array([0]*self.obs_signal_size, dtype=np.float32)
                            for sid in self.signal_agent_ids}
            global_vec = self._compute_global_state(signal_local, [])
            self._inject_global(obs, global_vec)

        # 生命周期一致性诊断计数器（每个 agent 的 reward 帧数应 == obs 帧数 - 1）
        self._dbg_obs_count = {k: 1 for k in obs}
        self._dbg_rew_count = {}

        info = {agent_id: {} for agent_id in obs.keys()}

        return obs,info

    def init_agents(self):
        self.signal_agent_ids = read_signal_id()
        if self.scenario=='signal_platoon' or self.scenario=='signal' or self.pre_training:
            signals = {}
            for signal_agent_id in self.signal_agent_ids:
                id=signal_agent_id[6:]
                signals[signal_agent_id] = SignalAgent(id,signal_agent_id,self.control_interval)
            self.signals = signals
        if self.scenario=='signal_platoon' or self.scenario=='platoon' or self.pre_training:
            self.platoon_agent_ids=self.platoon_system.platoon_id_list
        if self.scenario=='signal_platoon':
            return set(self.signal_agent_ids+self.platoon_agent_ids)
        elif self.scenario=='signal':
            return set(self.signal_agent_ids)
        elif self.scenario=='platoon':
            return set(self.platoon_agent_ids)
    def get_policy_dict(self):
        policy_map={}
        policy_set=set()
        if self.scenario == 'signal_platoon' or self.scenario == 'signal':
            # 循环遍历signal列表，创建Policy Spec并存储到字典中
            for agent_id in self.signal_agent_ids:
                policy_set.add(agent_id)
                policy_map[agent_id]=agent_id

        if self.scenario == 'signal_platoon' or self.scenario == 'platoon':
            policy_set.add("platoon")
            for agent_id in self.platoon_agent_ids:
                policy_map[agent_id]="platoon"

        signal_policies=[]
        for agent_id in self.signal_agent_ids:
            signal_policies.append(agent_id)
        return policy_set,policy_map,signal_policies
    def init_input_dim_dict(self):
        shared_input_dim_dict={}
        input_dim_dict={}
        if self.pre_training or self.scenario=='signal_platoon':
            for agent_id in self.signal_agent_ids:
                shared_input_dim_dict['ss_' + agent_id] = self.obs_signal_size
                shared_input_dim_dict['ps_' + agent_id] = self.obs_signal_size
                input_dim_dict[agent_id]=self.obs_signal_size

            shared_input_dim_dict['sp_platoon']=self.obs_platoon_size
            input_dim_dict['platoon']=self.obs_platoon_size

            return input_dim_dict,shared_input_dim_dict

        if self.scenario == 'platoon':
            input_dim_dict['platoon']=self.obs_platoon_size
            return input_dim_dict,shared_input_dim_dict

        if self.scenario == 'signal':
            for agent_id in self.signal_agent_ids:
                shared_input_dim_dict['ss_' + agent_id] = self.obs_signal_size
                input_dim_dict[agent_id]=self.obs_signal_size

            return input_dim_dict,shared_input_dim_dict

    def init_space(self):
        observation_space_set = {}
        action_space_set = {}

        observation_space_policy={}
        action_space_policy={}
        obs_platoon_min=[-1.,-1.,-1.,-1.,-1.]
        obs_platoon_max=[500.,10.,20.,5.,5.]

        if self.scenario == 'signal_platoon' or self.scenario == 'signal':
            # 循环遍历signal列表，创建Policy Spec并存储到字典中
            for agent_id in self.signal_agent_ids:
                obs_space= {"local":gym.spaces.Box(np.float32(-1), np.float32(100), (self.obs_signal_size,))}
                for relevant_SA_id in relevant_ss_set[agent_id]:
                    obs_space[relevant_SA_id] = gym.spaces.Box(np.float32(-1), np.float32(100),
                                                                       (self.obs_signal_size,))
                if self.scenario == 'signal_platoon' or self.pre_training:
                    for i in range(self.nearest_platoon_number):
                        obs_space["platoon%d"%i]=gym.spaces.Box(np.array(obs_platoon_min),np.array(obs_platoon_max),dtype=np.float32)

                if self.central_critic:
                    obs_space["global"] = gym.spaces.Box(np.float32(-1e6), np.float32(1e6), (self.global_state_dim,))
                obs_space = gym.spaces.Dict(obs_space)
                observation_space_set[agent_id] = obs_space

                action_space = gym.spaces.Discrete(self.ac_signal_size)
                action_space_set[agent_id] = action_space

                observation_space_policy[agent_id] = obs_space
                action_space_policy[agent_id] = action_space

        if self.scenario == 'signal_platoon' or self.scenario == 'platoon':
            obs_space = {"local": gym.spaces.Box(np.array(obs_platoon_min),np.array(obs_platoon_max),dtype=np.float32)}
            if self.scenario == 'signal_platoon' or self.pre_training:
                obs_space["signal"] = gym.spaces.Box(np.float32(-1), np.float32(100), (self.obs_signal_size,))
                obs_space["signal_id_index"] = gym.spaces.Box(np.float32(-1), np.float32(100), (1,))

            if self.central_critic:
                obs_space["global"] = gym.spaces.Box(np.float32(-1e6), np.float32(1e6), (self.global_state_dim,))
            obs_space = gym.spaces.Dict(obs_space)
            action_space = gym.spaces.Discrete(self.ac_platooon_size)

            for agent_id in self.platoon_agent_ids:
                observation_space_set[agent_id] = obs_space
                action_space_set[agent_id] = action_space

            observation_space_policy['platoon'] = obs_space
            action_space_policy['platoon'] = action_space

        observation_space = gym.spaces.Dict(observation_space_set)
        action_space = gym.spaces.Dict(action_space_set)

        self.observation_space_policy=gym.spaces.Dict(observation_space_policy)
        self.action_space_policy=gym.spaces.Dict(action_space_policy)

        return observation_space, action_space


    def get_agent_ids(self):
        return self._agent_ids

    def seed(self, seed=None):
        return seed

    def simulate(self):
        self.avg_speed_eachsecond=[]
        self.fuel_consumption_eachcontrolstep=0
        for _ in range(self.control_interval):
            current_vehicles=traci.vehicle.getIDList()
            if self.scenario=='signal_platoon' or self.scenario=='platoon' or self.random_platoon:
                for agent_id in self.platoon_system.platoon_set:
                    self.platoon_system.platoon_set[agent_id].update_reward_info(current_vehicles)
                    self.platoon_system.platoon_set[agent_id].do_action(current_vehicles)

            traci.simulation.step()
            self.update_step_info()

        self.avg_speed_eachcontrolstep=np.mean(self.avg_speed_eachsecond)
        self.cur_sec += self.control_interval

    def step(self, action_dict):
        for agent_id, action in action_dict.items():
            if agent_id.startswith("signal"):
                signal_agent=self.signals[agent_id]
                signal_agent.action(action)
            if agent_id.startswith("platoon"):
                # action_dict 的键是唯一生命周期 id（uid），需先映射回 slot_id
                slot_id = self._uid_to_slot.get(agent_id, agent_id)
                if slot_id in self.platoon_system.platoon_set:
                    self.platoon_system.platoon_set[slot_id].save_action(action)

        if self.scenario=='signal' and self.random_platoon:
            for agent_id in self.platoon_system.platoon_set:
                random_action = np.random.randint(0, self.ac_platooon_size)
                self.platoon_system.platoon_set[agent_id].save_action(random_action)

        if self.scenario=='platoon' and self.random_signal:
            for tls in traci.trafficlight.getIDList():
                random_phase_index = np.random.randint(0, self.ac_signal_size)
                traci.trafficlight.setPhase(tls,random_phase_index)
                traci.trafficlight.setPhaseDuration(tls, self.control_interval)

        self.simulate()

        if self.scenario=='signal_platoon' or self.scenario=='platoon' or self.pre_training:
            self.platoon_system.update()

        done0 = False
        if self.cur_sec >= self.episode_length_sec:
            done0 = True

        obs_platoon_local={}
        obs_signal_local={}
        obs_platoon={}
        obs_signal={}
        reward_platoon={}
        reward_signal={}

        relevant_ps_set = {}
        signal_agent_reward=[]
        platoon_agent_reward=[]
        if self.scenario=='signal_platoon' or self.scenario=='signal' or self.pre_training:
            for agent_id in self.signal_agent_ids:
                signal_agent=self.signals[agent_id]
                obs_signal_local[agent_id]=np.array(signal_agent.get_obs(), dtype=np.float32)
                raw_reward = signal_agent.get_reward()
                reward_signal[agent_id]=raw_reward / self.signal_reward_scale
                signal_agent_reward.append(raw_reward)

        if self.scenario=='signal_platoon' or self.scenario=='platoon' or self.pre_training:

            for agent_id in self.platoon_system.platoon_set:
                platoon_agent=self.platoon_system.platoon_set[agent_id]
                obs_platoon_local[agent_id]=np.array(platoon_agent.get_obs(), dtype=np.float32)
                obs_platoon[agent_id] = {"local": obs_platoon_local[agent_id]}
                reward_platoon[agent_id]=platoon_agent.get_reward()

                # C: potential-based reward shaping。Φ(s)=weight*归一化车速（obs 索引2，max=20）。
                # shaping = gamma*Φ(s')-Φ(s)；首帧（无前值）不加，slot 死亡时清除前值。
                # 注：终止帧按惯例 Φ(terminal) 仍用当前状态值近似，作为启发式不影响策略最优性结论。
                if self.reward_shaping:
                    speed = float(obs_platoon_local[agent_id][2])
                    phi_new = self.shaping_weight * (speed / 20.0)
                    phi_prev = self._platoon_prev_phi.get(agent_id)
                    if phi_prev is not None:
                        reward_platoon[agent_id] += self.shaping_gamma * phi_new - phi_prev
                    self._platoon_prev_phi[agent_id] = phi_new

                platoon_agent_reward.append(reward_platoon[agent_id])

                if self.scenario=='signal_platoon' or self.pre_training:
                    ahead_signal, distance, _ = platoon_agent.get_ahead_signal()

                    if ahead_signal is not None:
                        relevant_sa = 'signal' + ahead_signal
                        relevant_ps_set[agent_id] = [relevant_sa, distance]
                        obs_index = [self.signal_agent_ids.index(relevant_sa)]
                        relevant_signal_obs = obs_signal_local[relevant_sa]
                    else:
                        obs_index=[-1]
                        relevant_signal_obs = np.array([-1] * self.obs_signal_size, dtype=np.float32)

                    obs_platoon[agent_id]["signal"] = relevant_signal_obs
                    obs_platoon[agent_id]["signal_id_index"]=np.array(obs_index, dtype=np.float32)

        if self.scenario=='signal_platoon' or self.scenario=='signal':
            for agent_id in self.signal_agent_ids:
                obs_signal[agent_id] = {"local": obs_signal_local[agent_id]}
                for relevant_SA_id in relevant_ss_set[agent_id]:
                    obs_signal[agent_id][relevant_SA_id] = obs_signal_local[relevant_SA_id]
                if self.scenario =='signal_platoon' or self.pre_training:
                    relevant_sp_set = reverse_relevant(relevant_ps_set, self.nearest_platoon_number,
                                                       self.signal_agent_ids)

                    for i in range(self.nearest_platoon_number):
                        relevant_PA_id = relevant_sp_set[agent_id][i]
                        if relevant_PA_id==-1:
                            obs_signal[agent_id]["platoon%d" % i] = np.array([-1]*self.obs_platoon_size, dtype=np.float32)
                        else:
                            obs_signal[agent_id]["platoon%d" % i] = obs_platoon_local[relevant_PA_id]

        self.ave_signal_agent_reward.append(np.mean(signal_agent_reward))

        if platoon_agent_reward !=[]:
            self.ave_platoon_agent_reward.append(np.mean(platoon_agent_reward))
        else:
            self.ave_platoon_agent_reward.append(0)

        # ---- 车队 slot -> 唯一生命周期 ID 转换 ----
        # obs_platoon / reward_platoon 内部仍以 slot_id 为键（供 signal 侧交叉引用）；
        # 对外（交给 RLlib）一律换成 uid，并满足两条契约：
        #   1) 某车队“首帧”（slot 之前已死亡被释放、本步重新出现）只发 obs 不发 reward
        #      —— agent 首次出现等同 init obs，不应携带 reward，否则 reward 比 value 多一帧；
        #   2) 死亡帧发 terminated=True 后释放 slot->uid 映射，下次复用得到全新 uid，
        #      杜绝“已 terminated 的 agent 复活”。
        obs_platoon_uid = {}
        reward_platoon_uid = {}
        platoon_terminated_uids = []
        if self.scenario=='signal_platoon' or self.scenario=='platoon':
            for slot_id in obs_platoon.keys():
                if slot_id in self._platoon_uid:
                    uid = self._platoon_uid[slot_id]
                    first_frame = False
                else:
                    uid = self._new_platoon_uid(slot_id)
                    first_frame = True
                obs_platoon_uid[uid] = obs_platoon[slot_id]
                if not first_frame:
                    reward_platoon_uid[uid] = reward_platoon[slot_id]
            for slot_id in self.platoon_system.platoon_set:
                if self.platoon_system.platoon_set[slot_id].condition==0:
                    uid = self._platoon_uid.get(slot_id)
                    if uid is not None:
                        platoon_terminated_uids.append(uid)

        if self.scenario == "signal_platoon":
            obs= {**obs_signal, **obs_platoon_uid}
            reward={**reward_signal,**reward_platoon_uid}
        elif self.scenario=="signal":
            obs={**obs_signal}
            reward = {**reward_signal}
        else:
            obs={**obs_platoon_uid}
            reward = {**reward_platoon_uid}

        if self.central_critic:
            platoon_local_list = list(obs_platoon_local.values())
            global_vec = self._compute_global_state(obs_signal_local, platoon_local_list)
            self._inject_global(obs, global_vec)

        info = {}
        terminateds = {}
        truncated={}
        for agent_id in obs.keys():
            terminateds[agent_id] = done0
            truncated[agent_id] = False
            info[agent_id] = {}

        # 车队驶离路网 = 该智能体真实终止（terminal）；只置 terminated，不置 truncated，
        # 二者矛盾会让 RLlib 在 GAE 对 bootstrap value 处理出现 off-by-one。
        for uid in platoon_terminated_uids:
            terminateds[uid]=True
            truncated[uid]=False

        # 释放本步死亡车队的 slot->uid 映射（下次该 slot 被复用时拿到全新 uid）
        for slot_id in list(self._platoon_uid.keys()):
            if slot_id in self.platoon_system.platoon_set and \
               self.platoon_system.platoon_set[slot_id].condition==0:
                dead_uid = self._platoon_uid.pop(slot_id)
                self._uid_to_slot.pop(dead_uid, None)
                self._platoon_prev_phi.pop(slot_id, None)  # C: 清除该 slot 的势函数前值

        terminateds["__all__"]= done0
        truncated["__all__"]= False

        # ---- 生命周期一致性诊断：累计每个 agent 的 obs / reward 出现帧数 ----
        for k in obs:
            self._dbg_obs_count[k] = self._dbg_obs_count.get(k, 0) + 1
        for k in reward:
            self._dbg_rew_count[k] = self._dbg_rew_count.get(k, 0) + 1
        # 在“本帧终止”的 agent 上立即检查（含中途死亡的车队 + episode 末的全体），
        # GAE 不报错的充要条件：reward 帧数 == obs 帧数 - 1。
        terminating = set(uid for uid in terminateds if uid != "__all__" and terminateds[uid])
        bad = []
        for k in terminating:
            oc = self._dbg_obs_count.get(k, 0)
            rc = self._dbg_rew_count.get(k, 0)
            if rc != oc - 1:
                bad.append((k, oc, rc))
        if bad:
            line = ("[GAE_DEBUG] ep%d 终止帧 reward/obs 不一致(应 reward==obs-1): "
                    % self.current_episode
                    + "; ".join("%s obs=%d rew=%d" % (k, oc, rc) for k, oc, rc in bad))
            print(line, flush=True)
            try:
                dbg = os.path.join(os.path.dirname(self.output_dir), "lifecycle_debug.txt")
                with open(dbg, "a") as f:
                    f.write(line + "\n")
            except Exception:
                pass

        if done0:
            vehicle_num= len(self.vehicle_for_episode)
            vehicle_output=vehicle_num-len(traci.vehicle.getIDList())

            speed=np.mean(self.avg_speed) if self.avg_speed else 0.0
            safe_vehicle_num = max(vehicle_num, 1)  # 防止无车 episode 除零
            safe_fuel = self.fuel_consumption if self.fuel_consumption > 0 else 1.0
            metrics_info = {'avg_wait_time':  self.waiting_time/safe_vehicle_num,'avg_fuel_consumption': self.fuel_consumption/safe_vehicle_num,'ave_travel_time':self.travel_time/safe_vehicle_num,
                            'veh*distance/fuelconsumption':self.veh_m/safe_fuel,'veh*distance':self.veh_m,
                            'vehicle_num':vehicle_num,'output':vehicle_output,'avg_speed':speed,"episode":self.current_episode}
            if self.scenario=='signal_platoon' or self.scenario=="platoon":
                metrics_info['ave_reward_platoon']=np.mean(self.ave_platoon_agent_reward)
            if self.scenario == 'signal_platoon' or self.scenario == "signal":
                metrics_info['ave_reward_signal'] = np.mean(self.ave_signal_agent_reward)
            self.write_to_csv([metrics_info], self.output_dir)

        return obs,reward,terminateds,truncated,info


    def write_to_csv(self, data, filename):
        """data: list of dicts。首次写入时输出表头，之后追加数据行。"""
        if not data:
            return
        out_dir = os.path.dirname(filename)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        write_header = not os.path.exists(filename) or os.path.getsize(filename) == 0
        with open(filename, mode='a', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=list(data[0].keys()))
            if write_header:
                writer.writeheader()
            for row in data:
                writer.writerow(row)

    def reset_info(self):
        self.edge_set = traci.edge.getIDList()
        self.fuel_consumption = 0
        self.avg_speed=[]
        self.waiting_time = 0
        self.travel_time=0
        self.veh_m=0
        self.vehicle_for_episode = set()


    def update_step_info(self):
        vehicles=traci.vehicle.getIDList()
        self.vehicle_for_episode.update(vehicles)

        fuel_consumption = 0
        waiting_time = 0
        veh_speed=0
        veh_sum=0
        travel_time=0
        for edge in self.edge_set:
            fuel_consumption +=traci.edge.getFuelConsumption(edge)
            waiting_time +=traci.edge.getLastStepHaltingNumber(edge)
            travel_time+=traci.edge.getLastStepVehicleNumber(edge)
            veh_num=traci.edge.getLastStepVehicleNumber(edge)
            speed=traci.edge.getLastStepMeanSpeed(edge)
            veh_speed+=veh_num*speed
            veh_sum+=veh_num

        # 防止路网内无车时除零崩溃（低需求 / warmup 阶段可能发生）
        mean_speed = veh_speed / veh_sum if veh_sum > 0 else 0.0
        self.avg_speed_eachsecond.append(mean_speed)
        self.avg_speed.append(mean_speed)
        self.fuel_consumption +=fuel_consumption
        self.travel_time+=travel_time
        self.veh_m+=veh_speed
        self.waiting_time += waiting_time

        self.fuel_consumption_eachcontrolstep += fuel_consumption




def reverse_relevant(input_dict, nearest_platoon_number, signal_set):
    if input_dict == {}:
        return {signal: [-1] * nearest_platoon_number for signal in signal_set}

    output_dict = {}
    for signal in signal_set:
        output_dict[signal] = [-1] * nearest_platoon_number

    for key, value in input_dict.items():
        s = value[0]
        if s in output_dict:
            signal_list = output_dict[s]
            signal_list.append(key)
    for signal, p_list in output_dict.items():
        if len(p_list) > nearest_platoon_number and -1 in p_list:
            p_list = [p for p in p_list if p != -1]
        valid_keys = sorted(p_list, key=lambda x: input_dict[x][1] if x != -1 else float('inf'))[:nearest_platoon_number]
        output_dict[signal] = valid_keys + [-1] * (nearest_platoon_number - len(valid_keys))

    return output_dict
