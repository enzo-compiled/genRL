import unittest

import numpy as np
import torch
from gymnasium.utils.env_checker import check_env

from genrl.agent.masked_dqn import MaskedDQN, RowPolicy
from genrl.env.repeat_env import RepeatResolutionEnv
from genrl.graph.feature_builder import K, build_features


class RepeatEnvTest(unittest.TestCase):
    def test_contract(self):
        check_env(RepeatResolutionEnv())

    def test_non_destructive_and_reproducible(self):
        env = RepeatResolutionEnv(seeds=[1])
        initial, _ = env.reset(seed=10)
        zones = list(env.zones)
        env.step(0)
        self.assertEqual(env.zones, zones)
        self.assertEqual(len(env.history), 1)
        obs, _ = env.reset(seed=10)
        np.testing.assert_array_equal(initial, obs)
        self.assertEqual(env.history, [])

    def test_invalid_is_not_destructive(self):
        env = RepeatResolutionEnv(seeds=[1])
        obs, info = env.reset()
        invalid = int(np.flatnonzero(info["action_mask"] == 0)[0])
        new_obs, reward, terminated, truncated, info = env.step(invalid)
        np.testing.assert_array_equal(obs, new_obs)
        self.assertEqual(reward, -0.55)
        self.assertEqual(env.history, [])
        self.assertFalse(terminated or truncated)
        self.assertTrue(info["invalid"])

    def test_features_reject_nan(self):
        with self.assertRaises(ValueError):
            build_features([{"id": "bad", "ambiguity": 0.1, "features": [float("nan")] * 7}])

    def test_mask_and_permutation(self):
        env = RepeatResolutionEnv(seeds=[1])
        model = MaskedDQN(RowPolicy, env, learning_starts=2, seed=3)
        obs, info = env.reset()
        for _ in range(20):
            model.exploration_rate = 1
            action, _ = model.predict(obs)
            self.assertEqual(info["action_mask"][int(action)], 1)
        with torch.no_grad():
            a = model.q_net(torch.tensor(obs[None]))
            permutation = list(reversed(range(K)))
            b = model.q_net(torch.tensor(obs[None, permutation]))
        torch.testing.assert_close(b, a[:, permutation])
        model.learn(40)


if __name__ == "__main__":
    unittest.main()
