import unittest

import numpy as np
from gymnasium.utils.env_checker import check_env

from genrl.prototypes.envs.branch_env import SPLITS, BranchEnv


def true_action(env):
    return next(i for i, (is_true, _) in enumerate(env._levels[env._depth]) if is_true)


def false_action(env):
    return next(i for i, (is_true, _) in enumerate(env._levels[env._depth]) if not is_true)


class BranchEnvTest(unittest.TestCase):
    def test_gymnasium_contract(self):
        check_env(BranchEnv(), skip_render_check=True)

    def test_splits_are_disjoint(self):
        sets = [set(r) for r in SPLITS.values()]
        for i, a in enumerate(sets):
            for b in sets[i + 1:]:
                self.assertFalse(a & b)

    def test_same_seed_same_graph(self):
        a, b = BranchEnv(), BranchEnv()
        obs_a, info_a = a.reset(seed=3)
        obs_b, info_b = b.reset(seed=3)
        self.assertEqual(info_a, info_b)
        np.testing.assert_array_equal(obs_a, obs_b)

    def test_following_true_branches_reaches_goal(self):
        env = BranchEnv()
        env.reset(seed=1)
        depth = len(env._levels)
        for i in range(depth):
            obs, reward, terminated, truncated, info = env.step(true_action(env))
        self.assertTrue(terminated and info["reached_goal"])
        self.assertEqual(reward, 1.0)
        with self.assertRaises(RuntimeError):
            env.step(0)

    def test_false_branch_ends_episode(self):
        env = BranchEnv()
        env.reset(seed=1)
        _, reward, terminated, truncated, info = env.step(false_action(env))
        self.assertEqual((reward, terminated, truncated, info["reached_goal"]), (-1.0, True, False, False))

    def test_observation_marks_existing_branches(self):
        env = BranchEnv(max_branches=4)
        obs, _ = env.reset(seed=2)
        count = len(env._levels[0])
        self.assertEqual(obs[0:2 * count:2].tolist(), [1.0] * count)
        self.assertEqual(obs[2 * count::2].tolist(), [0.0] * (4 - count))

    def test_invalid_action_is_penalized_and_truncates(self):
        env = BranchEnv(max_branches=4, max_depth=1, min_depth=1)
        env.reset(seed=2)
        missing = len(env._levels[0])
        truncated = False
        for _ in range(env.max_steps):
            _, reward, terminated, truncated, info = env.step(missing)
            self.assertEqual((reward, info["invalid_action"]), (-0.2, True))
        self.assertTrue(truncated)

    def test_invalid_parameters(self):
        for kwargs in ({"graph_seeds": []}, {"max_branches": 1}, {"min_depth": 5, "max_depth": 2}, {"noise": -1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                BranchEnv(**kwargs)


if __name__ == "__main__":
    unittest.main()
