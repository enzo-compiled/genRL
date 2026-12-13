import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from gymnasium.utils.env_checker import check_env

from genrl.env.branch_ranking_windows import BranchRankingWindowsEnv

ROOT = Path(__file__).resolve().parents[1]


class BranchRankingWindowsTest(unittest.TestCase):
    def test_window_sampling_mask_and_fair_case_schedule(self):
        branches = [{"segmento": f"u{i}", "orientacion": "+",
                     "numero_entradas": 1, "numero_salidas": 2} for i in range(13)]
        cases = [{"path": str(i), "branches": branches, "unscored": []} for i in range(3)]
        env = BranchRankingWindowsEnv(cases, capacity=5)
        check_env(env, skip_render_check=True)
        obs, info = env.reset(seed=42, options={"case_index": 0})
        first = [b["segmento"] for b in env.remaining]
        self.assertEqual(len(set(first)), 5)
        self.assertEqual(info["total_puntuables"], 13)
        self.assertEqual(info["tamano_ventana"], 5)
        obs2, _ = env.reset(seed=42, options={"case_index": 0})
        self.assertTrue(np.array_equal(obs, obs2))
        self.assertEqual(first, [b["segmento"] for b in env.remaining])
        indices = [env.reset()[1]["case_index"] for _ in range(3)]
        self.assertEqual(set(indices), {0, 1, 2})
        while env.remaining:
            _, _, done, truncated, _ = env.step(0)
        self.assertTrue(done)
        self.assertFalse(truncated)
        self.assertEqual(len(env.history), 5)

    def test_window_training_and_paired_evaluation(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            graph = base / "graph.gfa"
            graph.write_text("".join(f"S\t{x}\tAAAA\n" for x in "abcdef")
                             + "L\ta\t+\tb\t+\t0M\nL\tb\t+\tc\t+\t0M\n"
                             + "L\tb\t+\td\t+\t0M\nL\te\t+\td\t+\t0M\n"
                             + "L\te\t+\tf\t+\t0M\n", encoding="ascii")
            model, report = base / "model", base / "eval.json"
            env = os.environ.copy()
            env["PYTHONPATH"] = str(ROOT / "src")
            def run(script, *args):
                return subprocess.run([sys.executable, str(ROOT / "scripts" / script), *map(str, args)],
                                      env=env, text=True, capture_output=True, timeout=120)
            train = run("train_branch_ranking.py", "--grafos", graph, "--salida", model,
                        "--ventanas", "--capacidad", 1, "--timesteps", 120)
            self.assertEqual(train.returncode, 0, train.stderr)
            training = json.loads((model / "entrenamiento.json").read_text())
            self.assertEqual(training["escenario"], "branch_ranking_ventanas_v1")
            self.assertGreater(training["grafos"][0]["ventanas_iniciadas"], 0)
            result = run("evaluate_branch_ranking_windows.py", "--entrenamiento", model,
                         "--grafos", graph, "--salida", report, "--ventanas", 2,
                         "--repeticiones-azar", 2)
            self.assertEqual(result.returncode, 0, result.stderr)
            case = json.loads(report.read_text())["casos"][0]
            for window in case["ventanas"]:
                expected = set(window["candidatas"])
                for policy in window["politicas"].values():
                    for run in policy["episodios"]:
                        self.assertEqual({entry["zona"] for entry in run["orden"]}, expected)
                        self.assertTrue(run["recorrido_completo"])


if __name__ == "__main__":
    unittest.main()
