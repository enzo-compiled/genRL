"""DQN con máscara tanto en exploración como en objetivos de aprendizaje."""

import numpy as np
import torch as th
from torch import nn
from torch.nn import functional as functional
from stable_baselines3 import DQN
from stable_baselines3.dqn.policies import DQNPolicy, QNetwork


class RowNetwork(QNetwork):
    """Codificador compartido por zona con contexto medio de zonas válidas."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        features = self.observation_space.shape[1]
        self.encoder = nn.Sequential(nn.Linear(features, 64), nn.ReLU(), nn.Linear(64, 64))
        self.head = nn.Sequential(nn.Linear(128, 64), nn.ReLU(), nn.Linear(64, 1))
        del self.q_net

    def forward(self, obs):
        mask = obs[:, :, 0:1]
        encoded = self.encoder(obs)
        context = (encoded * mask).sum(dim=1, keepdim=True) / mask.sum(dim=1, keepdim=True).clamp(min=1)
        context = context.expand_as(encoded)
        return self.head(th.cat((encoded, context), dim=2)).squeeze(-1)


class RowPolicy(DQNPolicy):
    def make_q_net(self):
        net_args = self._update_features_extractor(self.net_args, features_extractor=None)
        return RowNetwork(**net_args).to(self.device)


class MaskedDQN(DQN):
    """La primera columna de cada fila es la máscara de acciones."""

    def predict(self, observation, state=None, episode_start=None, deterministic=False):
        obs = np.asarray(observation)
        vectorized = obs.ndim == 3
        batch = obs if vectorized else obs[None, ...]
        masks = batch[:, :, 0] > 0
        if not masks.any(axis=1).all():
            raise ValueError("No hay acciones válidas para predecir")
        if not deterministic and np.random.rand() < self.exploration_rate:
            actions = np.array([np.random.choice(np.flatnonzero(mask)) for mask in masks])
        else:
            with th.no_grad():
                tensor = th.as_tensor(batch, dtype=th.float32, device=self.device)
                q = self.q_net(tensor).masked_fill(~th.as_tensor(masks, device=self.device), -1e9)
                actions = q.argmax(dim=1).cpu().numpy()
        return (actions if vectorized else np.asarray(actions[0])), state

    def _sample_action(self, learning_starts, action_noise=None, n_envs=1):
        if self.num_timesteps < learning_starts:
            masks = self._last_obs[:, :, 0] > 0
            actions = np.array([np.random.choice(np.flatnonzero(mask)) for mask in masks])
        else:
            actions, _ = self.predict(self._last_obs, deterministic=False)
        return actions, actions

    def train(self, gradient_steps, batch_size=100):
        self.policy.set_training_mode(True)
        self._update_learning_rate(self.policy.optimizer)
        losses = []
        for _ in range(gradient_steps):
            batch = self.replay_buffer.sample(batch_size, env=self._vec_normalize_env)
            discounts = getattr(batch, "discounts", None)
            if discounts is None:
                discounts = self.gamma
            with th.no_grad():
                masks = batch.next_observations[:, :, 0] > 0
                nonterminal = batch.dones.reshape(-1) == 0
                if th.any(nonterminal & ~masks.any(dim=1)):
                    raise ValueError("Estado siguiente no terminal sin acciones válidas")
                next_q = self.q_net_target(batch.next_observations).masked_fill(~masks, -1e9).max(dim=1).values
                next_q = th.where(nonterminal, next_q, th.zeros_like(next_q)).reshape(-1, 1)
                target = batch.rewards + (1 - batch.dones) * discounts * next_q
            current = self.q_net(batch.observations).gather(1, batch.actions.long())
            loss = functional.smooth_l1_loss(current, target)
            self.policy.optimizer.zero_grad()
            loss.backward()
            th.nn.utils.clip_grad_norm_(self.policy.parameters(), self.max_grad_norm)
            self.policy.optimizer.step()
            losses.append(loss.item())
        self._n_updates += gradient_steps
        self.logger.record("train/n_updates", self._n_updates, exclude="tensorboard")
        self.logger.record("train/loss", np.mean(losses))
