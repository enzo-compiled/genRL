import tempfile
import unittest
from pathlib import Path

import numpy as np
from gymnasium.utils.env_checker import check_env

from genrl.prototypes.envs.hic_env import SPLITS, HiCBranchEnv
from genrl.prototypes.evaluation.hic import evaluate_hic, evidence_policy
from genrl.prototypes.training.train import train


class HiCEnvTest(unittest.TestCase):
    def test_contract(self):
        check_env(HiCBranchEnv(), skip_render_check=True)

    def test_splits_are_disjoint(self):
        splits = [set(values) for values in SPLITS.values()]
        for i, first in enumerate(splits):
            for second in splits[i + 1:]:
                self.assertFalse(first & second)

    def test_deterministic_cases_and_unknown_seed(self):
        env = HiCBranchEnv()
        first, _ = env.reset(options={"case_seed": 2})
        second, _ = env.reset(options={"case_seed": 2})
        np.testing.assert_array_equal(first, second)
        with self.assertRaises(ValueError):
            env.reset(options={"case_seed": 500})

    def test_missing_and_zero_are_distinct(self):
        env = HiCBranchEnv()
        obs, _ = env.reset(options={"case_seed": 2})
        for exists, _, available, value in obs.reshape(-1, 4):
            if exists:
                self.assertEqual((available, value), (0, 0))
        obs, _ = env.reset(options={"case_seed": 0})
        self.assertTrue(all(row[2] == 1 for row in obs.reshape(-1, 4) if row[0]))
        self.assertEqual(evidence_policy(np.array([1, 0.8, 1, 0, 1, 0.5, 0, 0, 0, 0, 0, 0])), 1)

    def test_multiple_valid_choices_and_no_pruning(self):
        env = HiCBranchEnv()
        env.reset(options={"case_seed": 1})
        candidates = env._candidates
        valid = [i for i, candidate in enumerate(candidates) if candidate.valid]
        self.assertEqual(len(valid), 2)
        for action in valid:
            env.reset(options={"case_seed": 1})
            _, reward, terminated, truncated, info = env.step(action)
            self.assertEqual((reward, terminated, truncated, info["outcome"]), (1, True, False, "valid"))
            self.assertEqual(env._candidates, candidates)

    def test_abstain_wrong_invalid_and_reset(self):
        env = HiCBranchEnv()
        env.reset(options={"case_seed": 0})
        wrong = next(i for i, candidate in enumerate(env._candidates) if not candidate.valid)
        self.assertEqual(env.step(wrong)[-1]["outcome"], "invalid_choice")
        with self.assertRaises(RuntimeError):
            env.step(0)
        env.reset(options={"case_seed": 0})
        self.assertEqual(env.step(env.abstain_action)[1], 0.2)
        for case_seed in env.case_seeds:
            env.reset(options={"case_seed": case_seed})
            if len(env._candidates) < env.max_branches:
                self.assertEqual(env.step(len(env._candidates))[-1]["outcome"], "invalid")
                break
        else:
            self.fail("No se genero un caso con posicion vacia")
        with self.assertRaises(ValueError):
            env.reset(options={"unexpected": 1})

    def test_training_evaluation_and_scenarios(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "model"
            train(path, timesteps=200, env_name="hic")
            results = evaluate_hic(path, split="test")
        for policy in results.values():
            self.assertEqual(policy["cases"], 100)
            self.assertEqual(sum(policy[key] for key in ("valid", "invalid_choice", "invalid", "abstain")), 100)
            self.assertEqual(set(policy["by_scenario"]), {"single", "multiple", "missing", "conflict"})
        self.assertEqual(results["abstain"]["abstain"], 100)


if __name__ == "__main__":
    unittest.main()
