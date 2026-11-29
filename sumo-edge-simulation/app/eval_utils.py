# -*- coding: utf-8 -*-
"""旧版 RLlib checkpoint（policies/<policy_id>/policy_state.pkl 格式，
train.py joint_sync_train 保存的即此格式）的加载与手动 rollout 评估工具。

背景：evaluate.py 原来的加载方式从 <ckpt>/learner/module_state/<policy_id>
读权重（new API stack 格式），旧版 checkpoint 没有该路径，只会打印警告然后
用随机初始化权重评估。本模块改用 Algorithm.from_checkpoint —— 与 train.py
交替训练时重载 checkpoint 相同的、已验证可用的路径 —— 再手动驱动环境评估。
"""
import os

from ray import tune
from ray.rllib.algorithms import Algorithm
from ray.rllib.env import MultiAgentEnv
from ray.rllib.models.preprocessors import get_preprocessor


def _redirect_unwritable_paths(state, cfg):
    """把 checkpoint 状态里“不存在或不可写”的绝对路径重定向到当前项目本地目录。

    修复目标（推理部署兼容性）：训练环境 bake 进 checkpoint 的 Mac 绝对路径
    （config.output / state.logdir）在 Linux 节点上不存在或不可写，RLlib 恢复
    算法时会 os.makedirs 该路径导致 PermissionError。仅重定向不可写路径：
    路径存在且可写（如 Mac 上 evaluate.py）时保持原行为。
    """
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "edge_deploy", "logs", "ray_output")
    for key, in_cfg in (("output", True), ("logdir", False)):
        if in_cfg:
            if hasattr(cfg, key):
                path = getattr(cfg, key)
            elif isinstance(cfg, dict):
                path = cfg.get(key)
            else:
                continue
        else:
            path = state.get(key)
        if not isinstance(path, str) or not path:
            continue
        if os.path.isdir(path) and os.access(path, os.W_OK):
            continue
        target = base if key == "output" else os.path.join(base, "logdir")
        try:
            os.makedirs(target, exist_ok=True)
        except OSError as e:
            print("cannot create redirect dir %s: %s" % (target, e))
            continue
        if in_cfg:
            if hasattr(cfg, key):
                setattr(cfg, key, target)
            else:
                cfg[key] = target
        else:
            state[key] = target
        print("redirected %s: %r -> %r (not writable on this node)" % (key, path, target))


def is_new_stack_checkpoint(check_point_dir):
    """新版（new API stack）checkpoint 才有 learner/module_state 目录。"""
    return os.path.isdir(os.path.join(check_point_dir, "learner", "module_state"))


class _SpacesOnlyEnv(MultiAgentEnv):
    """只提供观测/动作空间的占位环境，reset/step 均不触碰 SUMO。

    背景：tune.register_env 会 pickle 环境创建函数，Algorithm.from_state 重建
    worker 时 unpickle 出真实环境的副本并 reset 它——副本会抢先启动一个多余的
    SUMO 并占用 traci 'default' 连接，导致真正评估用的环境 traci.start 冲突。
    给 Algorithm 注册这个占位环境即可：它只用于 worker 装配（我们从不用
    Algorithm 采样），真实环境由 rollout_episodes 手动驱动。
    """

    def __init__(self, observation_space, action_space, agent_ids):
        self.observation_space = observation_space
        self.action_space = action_space
        self._agent_ids = set(agent_ids)
        self._obs_space_in_preferred_format = True
        self._action_space_in_preferred_format = True
        super().__init__()

    def _one_agent(self):
        return next(iter(self.observation_space.spaces))

    def reset(self, *, seed=None, options=None):
        aid = self._one_agent()
        return {aid: self.observation_space[aid].sample()}, {aid: {}}

    def step(self, action_dict):
        aid = self._one_agent()
        return ({aid: self.observation_space[aid].sample()}, {aid: 0.0},
                {"__all__": True, aid: True}, {"__all__": False, aid: False}, {aid: {}})


class CheckpointPolicyRunner:
    """从旧版 checkpoint 恢复各 policy，并提供逐 agent 的动作推理。

    checkpoint 里保存的配置引用的环境名是训练时注册的 "env"，这里会把该名字
    注册成占位环境（_SpacesOnlyEnv），真实评估环境 env 只用来取各 policy 的
    观测空间、并由 rollout_episodes 手动驱动。
    """

    def __init__(self, check_point_dir, policy_set, policy_map_fn, env, explore=False):
        stub = _SpacesOnlyEnv(env.observation_space, env.action_space, env.get_agent_ids())
        tune.register_env("env", lambda _: stub)
        self.trainer = self._load(check_point_dir, policy_set, policy_map_fn)
        self.policy_map_fn = policy_map_fn
        self.explore = explore
        # 训练时 obs 经 RolloutWorker 的 preprocessor 展平后进入策略网络
        # （checkpoint 权重首层输入维度 = Dict obs 展平维度）。手动 rollout
        # 必须做同样的展平，preprocessor 按各 policy 的观测空间构建。
        self._policies = {}
        self._preps = {}
        for pid in policy_set:
            self._policies[pid] = self.trainer.get_policy(pid)
            space = env.observation_space_policy[pid]
            self._preps[pid] = get_preprocessor(space)(space)

    @staticmethod
    def _load(check_point_dir, policy_set, policy_map_fn):
        """优先按 num_rollout_workers=0 恢复（评估只用 local worker 推理，避免按训练时的
        worker 数重建一堆采样进程、与可能正在跑的训练争资源）；失败则回退到
        train.py 使用的标准 from_checkpoint。"""
        try:
            from ray.rllib.utils.checkpoints import get_checkpoint_info
            checkpoint_info = get_checkpoint_info(check_point_dir)
            state = Algorithm._checkpoint_info_to_algorithm_state(
                checkpoint_info=checkpoint_info,
                policy_ids=set(policy_set),
                policy_mapping_fn=policy_map_fn,
                policies_to_train=[],
            )
            cfg = state.get("config")
            if hasattr(cfg, "num_rollout_workers"):
                cfg.num_rollout_workers = 0
            elif isinstance(cfg, dict):
                cfg["num_workers"] = 0
            # 推理部署兼容性修复：训练机（Mac）bake 进 checkpoint 的绝对路径
            # （如 /home/<user>/results）在 Linux 节点上不存在或不可写，RLlib 恢复时
            # 创建 RolloutWorker 会 os.makedirs 该路径而 PermissionError。
            # 仅在“不存在或不可写”时重定向到当前项目 edge_deploy/logs/ray_output
            # （自动创建）；路径存在且可写时保持原行为（Mac 上 evaluate.py 不受影响）。
            _redirect_unwritable_paths(state, cfg)
            trainer = Algorithm.from_state(state)
            print("checkpoint restored with num_rollout_workers=0")
            return trainer
        except Exception as e:
            print("worker-trim restore failed (%s: %s), falling back to "
                  "Algorithm.from_checkpoint" % (type(e).__name__, e))
            return Algorithm.from_checkpoint(
                checkpoint=check_point_dir,
                policy_ids=set(policy_set),
                policy_mapping_fn=policy_map_fn,
                policies_to_train=[],
            )

    def compute_action(self, agent_id, obs):
        pid = self.policy_map_fn(agent_id)
        flat = self._preps[pid].transform(obs)
        action, _, _ = self._policies[pid].compute_single_action(flat, explore=self.explore)
        return action

    def stop(self):
        self.trainer.stop()


def rollout_episodes(runner, env, episodes=3, verbose=True, seed_base=None):
    """手动驱动环境跑 episodes 个完整 episode。
    每个 episode 结束时环境自己会把指标（ATT/AWT/油耗等）追加进 output_dir 的 CSV。

    seed_base 非 None 时，第 ep 个回合使用 seed_base + ep；这样多个 checkpoint
    可在同一组 SUMO 随机交通 realization 上做配对比较。
    """
    for ep in range(episodes):
        episode_seed = None if seed_base is None else seed_base + ep
        obs, _ = env.reset(seed=episode_seed)
        done = False
        steps = 0
        while not done:
            actions = {aid: runner.compute_action(aid, o) for aid, o in obs.items()}
            obs, _, terminateds, _, _ = env.step(actions)
            steps += 1
            done = terminateds.get("__all__", False)
        if verbose:
            seed_msg = "" if episode_seed is None else ", seed=%d" % episode_seed
            print("  episode %d/%d done (%d control steps%s)" %
                  (ep + 1, episodes, steps, seed_msg))
