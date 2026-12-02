import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from gymnasium.utils.env_checker import check_env

from genrl.env.branch_ranking import BranchRankingEnv, branch_product, load_ranking_cases

ROOT = Path(__file__).resolve().parents[1]


class BranchRankingTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.graph = Path(self.tmp.name) / "graph.gfa"
        self.graph.write_text(
            "".join(f"S\t{x}\tAAAA\n" for x in "abcdefghij")
            + "L\ta\t+\tb\t+\t0M\nL\tb\t+\tc\t+\t0M\nL\tb\t+\td\t+\t0M\n"
            + "L\te\t+\tf\t+\t0M\nL\tg\t+\tf\t+\t0M\n"
            + "L\tf\t+\th\t+\t0M\nL\tf\t+\ti\t+\t0M\n"
            + "L\tj\t+\th\t+\t0M\nL\tj\t+\ti\t+\t0M\n", encoding="ascii")

    def test_mask_reward_and_all_scored_candidates(self):
        cases = load_ranking_cases([self.graph])
        env = BranchRankingEnv(cases, capacity=20)
        check_env(env, skip_render_check=True)
        obs, info = env.reset(seed=42)
        self.assertEqual(info["sin_puntuacion"], len(cases[0]["unscored"]))
        self.assertEqual(int(obs[:, 0].sum()), len(cases[0]["branches"]))
        self.assertGreater(info["sin_puntuacion"], 0)
        _, penalty, done, truncated, invalid = env.step(19)
        self.assertEqual(penalty, -1.0)
        self.assertTrue(invalid["invalid"])
        self.assertFalse(done or truncated)
        visited = []
        while env.remaining:
            expected_product = branch_product(env.remaining[0])
            obs, reward, terminated, truncated, result = env.step(0)
            self.assertEqual(reward, 2 / expected_product)
            self.assertFalse(truncated)
            visited.append(result["zona"])
        self.assertTrue(terminated)
        self.assertEqual(len(set(visited)), len(cases[0]["branches"]))
        self.assertEqual(int(obs[:, 0].sum()), 0)
        with self.assertRaises(RuntimeError):
            env.step(0)
        with self.assertRaises(ValueError):
            BranchRankingEnv(cases, capacity=1)

    def test_training_and_evaluation_cli(self):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "src")
        out = Path(self.tmp.name) / "model"
        evaluation = Path(self.tmp.name) / "eval.json"
        train = subprocess.run([sys.executable, str(ROOT / "scripts/train_branch_ranking.py"),
                                "--grafos", str(self.graph), "--salida", str(out),
                                "--capacidad", "20", "--timesteps", "120"],
                               env=env, text=True, capture_output=True, timeout=120)
        self.assertEqual(train.returncode, 0, train.stderr)
        self.assertEqual(json.loads((out / "entrenamiento.json").read_text())["timesteps_ejecutados"], 120)
        run = subprocess.run([sys.executable, str(ROOT / "scripts/evaluate_branch_ranking.py"),
                              "--entrenamiento", str(out), "--grafos", str(self.graph),
                              "--salida", str(evaluation), "--repeticiones-azar", "2"],
                             env=env, text=True, capture_output=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(evaluation.read_text())
        policies = report["casos"][0]["politicas"]
        self.assertEqual(policies["producto"]["episodios"][0]["inversiones"], 0)
        for policy in policies.values():
            self.assertTrue(all(episode["recorrido_completo"] for episode in policy["episodios"]))
        again = subprocess.run([sys.executable, str(ROOT / "scripts/train_branch_ranking.py"),
                                "--grafos", str(self.graph), "--salida", str(out)],
                               env=env, text=True, capture_output=True, timeout=120)
        self.assertNotEqual(again.returncode, 0)

    def test_more_than_eight_candidates_are_visible_and_visited(self):
        branches = [{"segmento": f"u{i}", "orientacion": "+",
                     "numero_entradas": 1, "numero_salidas": 2} for i in range(12)]
        env = BranchRankingEnv([{"path": "fixture", "branches": branches, "unscored": []}], capacity=16)
        observation, _ = env.reset(seed=7)
        self.assertEqual(int(observation[:, 0].sum()), 12)
        while env.remaining:
            observation, _, terminated, truncated, _ = env.step(0)
        self.assertTrue(terminated)
        self.assertFalse(truncated)
        self.assertEqual(len({record["zona"] for record in env.history}), 12)
        self.assertEqual(int(observation[:, 0].sum()), 0)


if __name__ == "__main__":
    unittest.main()
