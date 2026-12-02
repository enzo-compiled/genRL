import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from genrl.graph.branch_inventory import inventory_branches
from genrl.graph.gfa_parser import load_gfa


ROOT = Path(__file__).resolve().parents[1]


class BranchInventoryTest(unittest.TestCase):
    def test_oriented_links_incoming_reverse_and_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "graph.gfa"
            path.write_text(
                "S\ta\tAAAA\nS\tb\tCCCC\nS\tc\tGGGG\nS\td\tTTTT\n"
                "L\td\t+\ta\t+\t0M\nL\ta\t+\tb\t+\t0M\n"
                "L\ta\t+\tc\t-\t0M\nL\tb\t-\ta\t-\t0M\n",
                encoding="ascii",
            )
            zones = inventory_branches(load_gfa(path))
            self.assertEqual(len(zones), 1)
            zone = zones[0]
            self.assertEqual((zone["segmento"], zone["orientacion"]), ("a", "+"))
            self.assertEqual((zone["numero_entradas"], zone["numero_salidas"]), (1, 2))
            self.assertEqual([(n["segmento"], n["orientacion"]) for n in zone["salidas"]],
                             [("b", "+"), ("c", "-")])
            self.assertEqual(zone["entradas"][0]["segmento"], "d")
            self.assertEqual(zone["salidas_que_vuelven_a_bifurcarse"], 0)

    def test_successor_branches_are_counted_in_the_traversal_orientation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "graph.gfa"
            path.write_text(
                "".join(f"S\t{x}\tAAAA\n" for x in "abcdef")
                + "L\ta\t+\tb\t+\t0M\nL\ta\t+\tc\t-\t0M\n"
                + "L\tc\t-\td\t+\t0M\nL\tc\t-\te\t+\t0M\n"
                + "L\tb\t-\tf\t+\t0M\n",
                encoding="ascii",
            )
            zones = inventory_branches(load_gfa(path))
            zone = next(z for z in zones if (z["segmento"], z["orientacion"]) == ("a", "+"))
            self.assertEqual(zone["salidas_que_vuelven_a_bifurcarse"], 1)

    def test_reverse_orientation_branch_and_no_branches(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "graph.gfa"
            path.write_text(
                "S\ta\tAAAA\nS\tb\tCCCC\nS\tc\tGGGG\n"
                "L\tb\t+\ta\t+\t0M\nL\tc\t-\ta\t+\t0M\n",
                encoding="ascii",
            )
            zones = inventory_branches(load_gfa(path))
            self.assertEqual([(z["segmento"], z["orientacion"]) for z in zones], [("a", "-")])
            self.assertEqual([(n["segmento"], n["orientacion"]) for n in zones[0]["salidas"]],
                             [("b", "-"), ("c", "+")])
            path.write_text("S\ta\tAAAA\nS\tb\tCCCC\nL\ta\t+\tb\t+\t0M\n", encoding="ascii")
            self.assertEqual(inventory_branches(load_gfa(path)), [])

    def test_cli_json_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            graph = Path(tmp) / "graph.gfa"
            graph.write_text("S\ta\tAAAA\nS\tb\tCCCC\nS\tc\tGGGG\n"
                             "L\ta\t+\tb\t+\t0M\nL\ta\t+\tc\t+\t0M\n", encoding="ascii")
            output = Path(tmp) / "report.json"
            env = os.environ.copy()
            env["PYTHONPATH"] = str(ROOT / "src")
            command = [sys.executable, str(ROOT / "scripts/inventariar_bifurcaciones.py"),
                       str(graph), "--salida", str(output)]
            first = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["bifurcaciones_orientadas"], 1)
            self.assertEqual(report["bifurcaciones"][0]["clasificacion"], "no_clasificada")
            second = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8")), report)


if __name__ == "__main__":
    unittest.main()
