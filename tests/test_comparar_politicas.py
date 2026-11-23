import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "comparar_politicas.py"
spec = importlib.util.spec_from_file_location("comparar_politicas", SCRIPT)
comparison = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparison)


class ComparePoliciesTest(unittest.TestCase):
    def test_baselines_use_only_valid_actions(self):
        obs = np.zeros((8, 8), dtype=np.float32)
        obs[:2, 0] = 1
        obs[0, 4], obs[1, 4] = 0.1, 0.9
        obs[0, 3], obs[1, 3] = 0.8, 0.2
        rng = np.random.default_rng(42)
        self.assertEqual(comparison.select_action("mayor_ambiguedad", obs, None, rng), 0)
        self.assertEqual(comparison.select_action("mayor_margen_lecturas", obs, None, rng), 1)
        self.assertEqual(comparison.select_action("mayor_soporte_lecturas", obs, None, rng), 0)
        self.assertEqual(comparison.select_action("soporte_y_margen", obs, None, rng), 0)
        self.assertTrue(all(comparison.select_action("azar", obs, None, rng) in (0, 1)
                            for _ in range(100)))

    def test_coupled_cli_is_reproducible_and_reports_distinct_case(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp) / "model.zip"
            env = os.environ.copy()
            env["PYTHONPATH"] = str(ROOT / "src")
            subprocess.run([sys.executable, str(ROOT / "scripts/train.py"), "--scenario", "coupled",
                            "--timesteps", "5", "--output", str(model), "--device", "cpu"],
                           env=env, cwd=ROOT, check=True, capture_output=True, timeout=120)
            command = [sys.executable, str(SCRIPT), str(model), "--scenario", "coupled",
                       "--random-repeats", "12", "--seed", "7"]
            reports = []
            for _ in range(2):
                result = subprocess.run(command, env=env, cwd=ROOT, check=True, text=True,
                                        capture_output=True, timeout=120)
                reports.append(json.loads(result.stdout.splitlines()[-1]))
            self.assertEqual(reports[0], reports[1])
            report = reports[0]
            self.assertEqual(report["casos_distintos"], 1)
            self.assertEqual(report["politicas"]["azar"]["episodios"], 12)
            self.assertEqual(report["politicas"]["dqn"]["episodios"], 1)
            heuristic = report["politicas"]["mayor_ambiguedad"]
            self.assertEqual(heuristic["resultados"], {"incorrecta": 1, "correcta": 1})
            run = heuristic["casos"][0]["episodios"][0]
            self.assertEqual([x["zona"] for x in run["transiciones"]], ["B", "A"])
            self.assertAlmostEqual(run["recompensa_total"], -6.4)


if __name__ == "__main__":
    unittest.main()
