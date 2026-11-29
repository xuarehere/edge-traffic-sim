import copy

from ray.rllib.utils.torch_utils import convert_to_torch_tensor
from ray.rllib.algorithms.ppo.ppo_catalog import PPOCatalog
from ray.rllib.algorithms.ppo.torch.ppo_torch_rl_module import PPOTorchRLModule
from ray.rllib.policy.sample_batch import SampleBatch

from ray.rllib.core.rl_module.marl_module import (
    MultiAgentRLModuleConfig,
    MultiAgentRLModule,
)
from typing import (
    Any,
    Dict)
import gymnasium as gym

from ray.rllib.utils import override
from ray.rllib.utils.nested_dict import NestedDict
from ray.rllib.core.models.configs import ModelConfig
from ray.rllib.core.models.configs import (
    MLPEncoderConfig,
)
import torch
import torch.nn as nn

from Environment.network_information import sa_get_relevant_agent

relevant_ss_set,relevant_sp_num=sa_get_relevant_agent()

class SP_PPOCatalog(PPOCatalog):
    def _get_encoder_config(
            cls,
            observation_space: gym.Space,
            model_config_dict: dict,
            action_space: gym.Space = None,
            view_requirements=None,
    ) -> ModelConfig:
        encoder_config = MLPEncoderConfig(
            input_dims=[model_config_dict["contacter_dim"]],
            hidden_layer_dims=[model_config_dict["contacter_out"]],
            hidden_layer_activation="relu",
            hidden_layer_use_layernorm=False,
            output_layer_dim=None,  # maybe None or an int
        )
        return encoder_config

class SPTorchRLModuleWithSharedGlobalEncoder(PPOTorchRLModule):
    """An RLModule with a shared encoder between agents for global observation."""

    def __init__(
        self, config,shared_encoder: nn.Module,input_dim,self_hidden_dim
                ,module_id:None,scenario=None,signal_agent_list=None,pre_training=False,
                central_vf: nn.Module = None, gnn_type='cat', attn=None
    ) -> None:
        super().__init__(config=config)
        self.shared_encoder = shared_encoder
        self.self_encoder = nn.Sequential(torch.nn.Linear(input_dim, self_hidden_dim))
        self.module_id=module_id
        self.signal_agent_list=signal_agent_list
        self.scenario=scenario
        self.pre_training=pre_training
        # V2: 本策略专属的集中式 critic（每个策略一个独立实例，输入全局状态 obs['global']）。
        self.central_vf = central_vf
        self.use_central_critic = central_vf is not None
        # A: 邻居聚合方式。'cat'=原始拼接；'attn'=注意力聚合（共享的 attn 投影 ModuleDict）。
        self.gnn_type = gnn_type
        self.attn = attn

    def _attn_pool(self, q_self, neighbor_encs, mask, proj):
        """注意力池化：query=自身编码经 proj 投影，对邻居编码做掩码 softmax 加权求和。

        q_self:        (B, d_self)   自身编码
        neighbor_encs: (B, n, d_edge) 邻居编码（同一类边，已编码到该边隐藏维度）
        mask:          (B, n) bool   True=有效邻居，False=填充（-1 占位）
        proj:          Linear(d_self, d_edge)
        返回:          (B, d_edge)   聚合向量；无有效邻居的样本返回全 0。
        """
        q = proj(q_self)                                   # (B, d_edge)
        d = neighbor_encs.shape[-1]
        scores = (neighbor_encs * q.unsqueeze(1)).sum(-1) / (d ** 0.5)  # (B, n)
        neg_inf = torch.finfo(scores.dtype).min
        scores = scores.masked_fill(~mask, neg_inf)
        weights = torch.softmax(scores, dim=1)             # (B, n)
        # 全部邻居无效的样本：softmax 退化为均匀，需手动置 0，避免聚合到 -1 占位编码
        any_valid = mask.any(dim=1, keepdim=True)          # (B, 1)
        weights = torch.where(mask, weights, torch.zeros_like(weights))
        agg = (weights.unsqueeze(-1) * neighbor_encs).sum(1)  # (B, d_edge)
        return agg * any_valid.to(agg.dtype)

    def _central_value(self, obs):
        """用集中式 critic 计算 V(s)：输入 obs['global']，输出形状 (B,)。"""
        g = obs["global"]
        if not torch.is_tensor(g):
            g = convert_to_torch_tensor(g)
        return self.central_vf(g).squeeze(-1)

    def _forward_inference(self, batch: NestedDict) -> Dict[str, Any]:
        # 浅拷贝即可：只需要一个独立的容器来重绑 "obs" 键，不会修改原 batch 的叶子张量
        # （shared_obs_contact 产出的是新张量）。避免 deepcopy 整个 batch 的张量克隆开销。
        batch_copy = copy.copy(batch)
        batch_copy["obs"] = self.shared_obs_contact(batch["obs"])
        out = super()._forward_inference(batch_copy)
        if self.use_central_critic and SampleBatch.VF_PREDS in out:
            out[SampleBatch.VF_PREDS] = self._central_value(batch["obs"])
        return out

    @override(PPOTorchRLModule)
    def _forward_exploration(self, batch: NestedDict, **kwargs) -> Dict[str, Any]:
        batch_copy = copy.copy(batch)
        batch_copy["obs"] = self.shared_obs_contact(batch["obs"])
        out = super()._forward_exploration(batch_copy, **kwargs)
        # actor 只用拼接后的局部观测（不含 global），value 改走集中式 critic，
        # 保证“训练用全局信息、执行时动作不依赖全局信息”的 CTDE 性质。
        if self.use_central_critic and SampleBatch.VF_PREDS in out:
            out[SampleBatch.VF_PREDS] = self._central_value(batch["obs"])
        return out

    @override(PPOTorchRLModule)
    def _forward_train(self, batch: NestedDict) -> Dict[str, Any]:
        batch_copy = copy.copy(batch)
        batch_copy["obs"] = self.shared_obs_contact(batch["obs"])
        out = super()._forward_train(batch_copy)
        if self.use_central_critic:
            out[SampleBatch.VF_PREDS] = self._central_value(batch["obs"])
        return out

    @override(PPOTorchRLModule)
    def _compute_values(self, batch, device=None):
        if self.use_central_critic:
            obs = convert_to_torch_tensor(batch["obs"], device=device)
            return self._central_value(obs)
        batch_copy = copy.copy(batch)
        batch_copy = convert_to_torch_tensor(batch_copy, device=device)
        batch_copy["obs"] = self.shared_obs_contact(batch_copy["obs"])
        return super()._compute_values(batch_copy)
    def shared_obs_contact(self, obs):

        enc = self.self_encoder(obs['local'])
        contact = [enc]
        device = enc.device

        if self.gnn_type == 'attn':
            return self._attn_obs_contact(obs, enc, device)

        if self.scenario == "signal_platoon" or self.pre_training:
            if self.module_id.startswith("signal"):
                # signal agent
                for i in range(relevant_sp_num):
                    relevant_PA_obs=obs["platoon%d" % i]
                    relevant_PA_enc=[]
                    for b in range(len(relevant_PA_obs)):
                        # 兼容 tensor / list 两种形式的 -1 填充判断
                        # （tensor == list 返回逐元素布尔 tensor，直接用于 if 会报错）
                        obs_b = torch.as_tensor(relevant_PA_obs[b])
                        if bool(torch.all(obs_b == -1)):
                            encoded_value= torch.full((self.config.model_config_dict["sp_hidden_dim"],), -1.0, device=device)
                        else:
                            encoded_value=self.shared_encoder['sp_platoon'](relevant_PA_obs[b])
                        relevant_PA_enc.append(encoded_value)
                    relevant_PA_enc=torch.stack(relevant_PA_enc)
                    contact.append(relevant_PA_enc)
                for relevant_SA_id in relevant_ss_set[self.module_id]:
                    relevant_SA_enc = self.shared_encoder['ss_'+relevant_SA_id](obs[relevant_SA_id])
                    contact.append(relevant_SA_enc)
            else:
                # platoon agent
                signal_ids = [self.signal_agent_list[int(idx)] if idx != -1 else -1 for idx in obs['signal_id_index']]
                relevant_SA_encs=[]
                for b,sa in enumerate(signal_ids):
                    if sa==-1:
                        encoded_value= torch.full((self.config.model_config_dict["ps_hidden_dim"],), -1.0, device=device)
                    else:
                        encoded_value=self.shared_encoder['ps_'+sa](obs['signal'][b])
                    relevant_SA_encs.append(encoded_value)

                relevant_SA_enc = torch.stack(relevant_SA_encs)  # This assumes each encoder output is a tensor
                contact.append(relevant_SA_enc)

        else:
            if self.module_id.startswith("signal"):
                # signal agent
                for relevant_SA_id in relevant_ss_set[self.module_id]:
                    relevant_SA_enc = self.shared_encoder['ss_'+relevant_SA_id](obs[relevant_SA_id])
                    contact.append(relevant_SA_enc)

        cat = torch.cat(contact, dim=-1)
        return cat

    def _attn_obs_contact(self, obs, enc, device):
        """A: 注意力聚合版的观测拼接（与 cat 版输出语义对应，但每类边汇成一个定长向量）。

        signal: cat([self, attn_pool(ss 邻居), attn_pool(platoon 邻居)])
        platoon: cat([self, attn_pool(前方 signal)])
        维度与 train.py/evaluate.py 中 gnn_type='attn' 分支算出的 contacter_dim 一致。
        """
        contact = [enc]

        if self.scenario == "signal_platoon" or self.pre_training:
            if self.module_id.startswith("signal"):
                # ---- platoon 邻居（数量 relevant_sp_num，-1 占位作 mask）----
                sp_encs, sp_masks = [], []
                for i in range(relevant_sp_num):
                    pa = obs["platoon%d" % i]                      # (B, obs_platoon_size)
                    enc_i = self.shared_encoder['sp_platoon'](pa)  # (B, sp_out)
                    mask_i = ~torch.all(pa == -1, dim=-1)          # (B,)
                    sp_encs.append(enc_i)
                    sp_masks.append(mask_i)
                neigh = torch.stack(sp_encs, dim=1)                # (B, n_sp, sp_out)
                mask = torch.stack(sp_masks, dim=1)                # (B, n_sp)
                contact.append(self._attn_pool(enc, neigh, mask, self.attn['sp']))

                # ---- ss 邻居（信号恒存在，mask 全 True）----
                ss_encs = []
                for relevant_SA_id in relevant_ss_set[self.module_id]:
                    ss_encs.append(self.shared_encoder['ss_' + relevant_SA_id](obs[relevant_SA_id]))
                neigh = torch.stack(ss_encs, dim=1)                # (B, n_ss, ss_out)
                mask = torch.ones(neigh.shape[:2], dtype=torch.bool, device=device)
                contact.append(self._attn_pool(enc, neigh, mask, self.attn['ss']))
            else:
                # platoon agent：前方单个 signal（编码器随 signal 不同，逐样本构建）
                signal_ids = [self.signal_agent_list[int(idx)] if idx != -1 else -1
                              for idx in obs['signal_id_index']]
                ps_out = self.config.model_config_dict["ps_hidden_dim"]
                ps_encs, ps_masks = [], []
                for b, sa in enumerate(signal_ids):
                    if sa == -1:
                        ps_encs.append(torch.zeros(ps_out, device=device))
                        ps_masks.append(False)
                    else:
                        ps_encs.append(self.shared_encoder['ps_' + sa](obs['signal'][b]))
                        ps_masks.append(True)
                neigh = torch.stack(ps_encs, dim=0).unsqueeze(1)   # (B, 1, ps_out)
                mask = torch.tensor(ps_masks, dtype=torch.bool, device=device).unsqueeze(1)
                contact.append(self._attn_pool(enc, neigh, mask, self.attn['ps']))
        else:
            if self.module_id.startswith("signal"):
                ss_encs = []
                for relevant_SA_id in relevant_ss_set[self.module_id]:
                    ss_encs.append(self.shared_encoder['ss_' + relevant_SA_id](obs[relevant_SA_id]))
                neigh = torch.stack(ss_encs, dim=1)
                mask = torch.ones(neigh.shape[:2], dtype=torch.bool, device=device)
                contact.append(self._attn_pool(enc, neigh, mask, self.attn['ss']))

        return torch.cat(contact, dim=-1)



class SPTorchMultiAgentModuleWithSharedEncoder(MultiAgentRLModule):
    def __init__(self, config:MultiAgentRLModuleConfig) -> None:
        super().__init__(config)

    @override(MultiAgentRLModule)
    def setup(self):
        module_specs = self.config.modules
        module_spec = next(iter(module_specs.values()))
        signal_agent_list=module_spec.model_config_dict["signal_agent_list"]

        input_dim_dict=module_spec.model_config_dict["input_dim_dict"]
        shared_input_dim_dict=module_spec.model_config_dict["shared_input_dim_dict"]
        shared_output_dim_dict=module_spec.model_config_dict["shared_output_dim_dict"]


        scenario=module_spec.model_config_dict["scenario"]
        pre_training=module_spec.model_config_dict["pre_training"]
        shared_encoder=nn.ModuleDict()
        for id, input_dim in shared_input_dim_dict.items():
            shared_encoder[id] = nn.Sequential(
                torch.nn.Linear(input_dim, shared_output_dim_dict[id]))

        # V2: 每个策略各自独立的集中式 critic（输入定长全局状态、输出"本策略"的 value）。
        # 关键：不再共享同一个网络——signal 各自、platoon 各自的回报量级/语义差异很大
        # （如 signalnt1≈-3000 vs platoon≈+1.6），共享一个 V(s) 会让回归目标自相矛盾、
        # critic 退化成无意义折中。CTDE 中"集中"的是 critic 的输入信息（全局状态），
        # 而不是把所有策略塞进同一个输出网络。
        central_critic = module_spec.model_config_dict.get("central_critic", False)
        global_state_dim = module_spec.model_config_dict.get("global_state_dim", 0)
        central_vf_layernorm = module_spec.model_config_dict.get("central_vf_layernorm", False)
        use_cc = bool(central_critic and global_state_dim and global_state_dim > 0)

        def _build_central_vf():
            if central_vf_layernorm:
                return nn.Sequential(
                    nn.Linear(global_state_dim, 128), nn.LayerNorm(128), nn.ReLU(),
                    nn.Linear(128, 64), nn.LayerNorm(64), nn.ReLU(),
                    nn.Linear(64, 1),
                )
            return nn.Sequential(
                nn.Linear(global_state_dim, 128), nn.ReLU(),
                nn.Linear(128, 64), nn.ReLU(),
                nn.Linear(64, 1),
            )

        # A: 注意力聚合的 query 投影（每类边一个 Linear(self_dim, edge_out)），全模块共享。
        # query=自身编码（signal self=16, platoon self=32），key/value=邻居编码（边隐藏维度）。
        gnn_type = module_spec.model_config_dict.get("gnn_type", "cat")
        attn = None
        if gnn_type == "attn":
            # 各类边隐藏维度
            ss_out = next((v for k, v in shared_output_dim_dict.items() if k.startswith('ss')), 8)
            sp_out = module_spec.model_config_dict.get("sp_hidden_dim", 8)
            ps_out = module_spec.model_config_dict.get("ps_hidden_dim", 32)
            # signal / platoon 各自的 self 编码维度（query 维度）
            signal_self_dim = platoon_self_dim = None
            for mid, mspec in self.config.modules.items():
                d = mspec.model_config_dict["self_hidden_dim"]
                if mid.startswith("signal"):
                    signal_self_dim = d
                else:
                    platoon_self_dim = d
            attn = nn.ModuleDict()
            if signal_self_dim is not None:
                attn['ss'] = nn.Linear(signal_self_dim, ss_out)
                attn['sp'] = nn.Linear(signal_self_dim, sp_out)
            if platoon_self_dim is not None:
                attn['ps'] = nn.Linear(platoon_self_dim, ps_out)

        rl_modules = {}

        for module_id, module_spec in self.config.modules.items():
            rl_modules[module_id] = SPTorchRLModuleWithSharedGlobalEncoder(
                config=module_spec.get_rl_module_config(),
                shared_encoder=shared_encoder,
                input_dim=input_dim_dict[module_id],
                self_hidden_dim=module_spec.model_config_dict["self_hidden_dim"],
                module_id=module_id,
                scenario=scenario,
                signal_agent_list=signal_agent_list,
                pre_training=pre_training,
                # 每个 module 一个全新的 central critic 实例，参数独立、各自优化
                central_vf=_build_central_vf() if use_cc else None,
                gnn_type=gnn_type,
                attn=attn,  # 注意力投影全模块共享（与 shared_encoder 同样的共享语义）
            )

        self._rl_modules = rl_modules

        framework = None
        for module_id,module_spec in self.config.modules.items():
            if framework is None:
                framework = self._rl_modules[module_id].framework
            else:
                assert self._rl_modules[module_id].framework in [None, framework]
        self.framework = framework
