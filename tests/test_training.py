import tempfile
import unittest
from pathlib import Path

from genrl.prototypes.evaluation.evaluate import evaluate, evaluate_branch
from genrl.prototypes.training.train import train


class TrainingSmokeTest(unittest.TestCase):
    def test_branch_train_and_evaluate(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "model")
            train(path, timesteps=200, seed=0, env_name="branch")
            result = evaluate_branch(path, "val", episodes=5)
        for policy in ("dqn", "oracle", "random"):
            counts = result[policy]
            self.assertEqual(counts["goal"] + counts["dead_end"] + counts["truncated"], 5)
    def test_train_save_and_evaluate(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "model")
            train(path, timesteps=200, seed=0)
            self.assertTrue(path.with_suffix(".zip").exists())
            result = evaluate(path, episodes=5)
        for policy in ("dqn", "random"):
            counts = result[policy]
            self.assertEqual(counts["goal"] + counts["dead_end"] + counts["truncated"], 5)


if __name__ == "__main__":
    unittest.main()
