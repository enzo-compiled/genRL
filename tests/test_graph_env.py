import unittest
from gymnasium.utils.env_checker import check_env
from genrl.prototypes.envs.graph_env import GraphEnv


class GraphEnvTest(unittest.TestCase):
    def test_gymnasium_contract(self):
        check_env(GraphEnv(), skip_render_check=True)

    def test_successful_path(self):
        env = GraphEnv()
        self.assertEqual(env.reset(seed=7), (0, {}))
        self.assertEqual(env.step(0), (1, -0.01, False, False, {"invalid_action": False}))
        self.assertEqual(env.step(0), (3, -0.01, False, False, {"invalid_action": False}))
        self.assertEqual(env.step(0), (5, 1.0, True, False, {"invalid_action": False}))
        with self.assertRaises(RuntimeError):
            env.step(0)

    def test_dead_end(self):
        env = GraphEnv()
        env.reset()
        env.step(1)
        self.assertEqual(env.step(0), (4, -1.0, True, False, {"invalid_action": False}))

    def test_invalid_branch_and_time_limit(self):
        env = GraphEnv(max_steps=2)
        env.reset()
        env.step(1)
        self.assertEqual(env.step(1), (2, -0.2, False, True, {"invalid_action": True}))
        with self.assertRaises(RuntimeError):
            env.step(0)
        self.assertEqual(env.reset(), (0, {}))

    def test_terminal_at_time_limit(self):
        env = GraphEnv(max_steps=2)
        env.reset()
        env.step(1)
        self.assertEqual(env.step(0), (4, -1.0, True, False, {"invalid_action": False}))

    def test_invalid_input(self):
        for value in (0, -1, True, 1.5):
            with self.subTest(max_steps=value), self.assertRaises(ValueError):
                GraphEnv(max_steps=value)
        env = GraphEnv()
        with self.assertRaises(RuntimeError):
            env.step(0)
        env.reset()
        for action in (-1, 2, 1.5):
            with self.subTest(action=action), self.assertRaises(ValueError):
                env.step(action)


if __name__ == "__main__":
    unittest.main()
