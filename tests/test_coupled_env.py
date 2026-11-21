import copy
import unittest
from dataclasses import FrozenInstanceError, replace

import numpy as np
from gymnasium.utils.env_checker import check_env

from genrl.agent.masked_dqn import MaskedDQN, RowPolicy
from genrl.env.repeat_env import RepeatResolutionEnv
from genrl.graph.feature_builder import FEATURE_NAMES


class CoupledEnvTest(unittest.TestCase):
    def setUp(self):
        self.env = RepeatResolutionEnv(seeds=[7], scenario="coupled")

    def action_for(self, zone_id):
        return self.env._visible.index(zone_id)

    def test_contract_and_fixed_feature_schema(self):
        check_env(self.env, skip_render_check=True)
        obs, info = self.env.reset(seed=7)
        self.assertEqual(obs.shape, (8, 8))
        self.assertEqual(obs.dtype, np.float32)
        self.assertEqual(FEATURE_NAMES, (
            "is_valid", "multiplicity", "rel_length_ont", "ont_span_support",
            "ont_consensus_margin", "local_topology_deg", "hic_margin", "hic_available",
        ))
        np.testing.assert_array_equal(info["action_mask"], obs[:, 0])

    def test_order_changes_neighbor_evidence_and_outcome(self):
        obs, _ = self.env.reset(seed=7)
        before = obs[self.action_for("B")].copy()
        obs, reward_a, terminated, truncated, _ = self.env.step(self.action_for("A"))
        after = obs[self.action_for("B")]
        self.assertFalse(terminated or truncated)
        self.assertAlmostEqual(before[3], 0.6)
        self.assertAlmostEqual(after[3], 1.0)
        self.assertGreater(after[4], before[4])
        _, reward_b, terminated, _, info = self.env.step(self.action_for("B"))
        self.assertTrue(terminated)
        self.assertTrue(info["correct"])
        self.assertEqual([entry["path"] for entry in self.env.history], ["A1", "B1"])
        good_reward = reward_a + reward_b

        self.env.reset(seed=7)
        _, reward_b_first, _, _, info = self.env.step(self.action_for("B"))
        self.assertFalse(info["correct"])
        _, reward_a_second, _, _, _ = self.env.step(self.action_for("A"))
        self.assertEqual([entry["path"] for entry in self.env.history], ["B2", "A1"])
        self.assertAlmostEqual(good_reward - (reward_b_first + reward_a_second), 9.0)

    def test_base_remains_immutable_and_reset_restores_state(self):
        initial_obs, _ = self.env.reset(seed=7)
        initial_zones = copy.deepcopy(self.env.zones)
        base = self.env._base_case
        with self.assertRaises(FrozenInstanceError):
            base.zones[0].id = "changed"
        self.env.step(self.action_for("A"))
        self.assertEqual(self.env._base_case, base)
        self.assertEqual(len(self.env.zones[1]["candidates"]), 2)
        self.assertEqual(base.zones[1].candidates[0].score, 0.4)
        restored, _ = self.env.reset(seed=7)
        np.testing.assert_array_equal(initial_obs, restored)
        self.assertEqual(self.env.zones, initial_zones)
        self.assertEqual(self.env.history, [])

    def test_invalid_action_does_not_change_zones(self):
        obs, info = self.env.reset()
        zones = copy.deepcopy(self.env.zones)
        invalid = int(np.flatnonzero(info["action_mask"] == 0)[0])
        next_obs, _, _, _, info = self.env.step(invalid)
        np.testing.assert_array_equal(obs, next_obs)
        self.assertEqual(zones, self.env.zones)
        self.assertEqual(self.env.history, [])
        self.assertTrue(info["invalid"])

    def test_truth_does_not_drive_path_selection(self):
        base = self.env._base_case
        altered_b = replace(base.zones[1], true_path="B2")
        self.env._base_case = replace(base, zones=(base.zones[0], altered_b))
        self.env.reset()
        self.env.step(self.action_for("A"))
        _, _, _, _, info = self.env.step(self.action_for("B"))
        self.assertEqual(self.env.history[-1]["path"], "B1")
        self.assertFalse(info["correct"])

    def test_masked_training_and_prediction(self):
        model = MaskedDQN(RowPolicy, self.env, learning_starts=10, seed=3)
        model.learn(40)
        obs, info = self.env.reset()
        for deterministic, exploration in ((True, 0.0), (False, 1.0)):
            model.exploration_rate = exploration
            for _ in range(10):
                action, _ = model.predict(obs, deterministic=deterministic)
                self.assertEqual(info["action_mask"][int(action)], 1)


if __name__ == "__main__":
    unittest.main()
