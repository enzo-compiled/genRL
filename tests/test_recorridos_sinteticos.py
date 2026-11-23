import json
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from genrl.graph.evidence_case import EvidenceCase
from genrl.graph.gfa_parser import Graph, Link, Segment
from genrl.prototypes.synthetic.reads import reverse_complement
from genrl.reference.synthetic_walks import audit_synthetic_gaf, inspect_walk, load_synthetic_truth

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "analizar_recorridos_sinteticos", ROOT / "scripts" / "analizar_recorridos_sinteticos.py")
analysis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analysis)


class SyntheticWalkTest(unittest.TestCase):
    def setUp(self):
        segments = {name: Segment(name, seq, len(seq)) for name, seq in
                    (("a", "AAAACG"), ("r", "CGTTAA"), ("b", "AAGCCC"))}
        self.graph = Graph(segments, (Link("a", "+", "r", "+", "2M"),
                                      Link("r", "+", "b", "+", "2M")))
        self.sequence = "AAAACGTTAAGCCC"
        self.case = EvidenceCase(self.graph, (), {"ref": self.sequence}, {}, 0, 2)

    def test_exact_walk_both_strands_and_truth_bridge(self):
        reverse = reverse_complement(self.sequence)
        genome = self.sequence + "TTTT" + reverse
        truth = {
            "forward": (0, 14, "+", 0, self.sequence),
            "reverse": (18, 32, "-", 0, self.sequence),
            "short": (4, 10, "+", 0, genome[4:10]),
        }
        result = inspect_walk(self.case, ("a", "r", "b"), genome, truth, [(0, 4, 10)])
        self.assertEqual(result["ocurrencias_orientadas"], 2)
        first, second = result["ocurrencias"]
        self.assertEqual((first["inicio"], first["segmento_central"]), (0, [4, 10]))
        self.assertEqual(first["intervalos_repeticion_solapados"][0]["indice"], 0)
        self.assertEqual([x["id"] for x in first["lecturas_que_cruzan_ambos_flancos"]], ["forward"])
        self.assertEqual([x["id"] for x in second["lecturas_que_cruzan_ambos_flancos"]], ["reverse"])
        self.assertFalse(first["lecturas_que_cruzan_ambos_flancos"][0]["mapeo_exacto_unico_en_referencia"])
        absent = inspect_walk(self.case, ("a", "r", "b"), "T" * 50, {}, [])
        self.assertEqual(absent["estado"], "sin_coincidencia_exacta")

    def test_budget_indicator_requires_selected_unique_context_and_unique_read(self):
        read = {"mapeo_exacto_unico_en_referencia": True}
        walk = {"salida_seleccionada": True, "ocurrencias_orientadas": 1,
                "ocurrencias": [{"lecturas_que_cruzan_ambos_flancos": [read]}]}
        zone = {"recorridos": [walk]}
        self.assertTrue(analysis.oracle_potential(zone))
        walk["salida_seleccionada"] = False
        self.assertFalse(analysis.oracle_potential(zone))
        walk["salida_seleccionada"] = True
        walk["ocurrencias_orientadas"] = 2
        self.assertFalse(analysis.oracle_potential(zone))
        walk["ocurrencias_orientadas"] = 1
        for value in (False, None):
            read["mapeo_exacto_unico_en_referencia"] = value
            self.assertFalse(analysis.oracle_potential(zone))

    def test_overlapping_middle_segments_with_forward_reverse_and_bridges(self):
        segments = {name: Segment(name, seq, len(seq)) for name, seq in
                    (("a", "TTACGT"), ("r", "ACGTA"), ("b", "CGTACC"))}
        graph = Graph(segments, (Link("a", "+", "r", "+", "4M"),
                                 Link("r", "+", "b", "+", "4M")))
        case = EvidenceCase(graph, (), {}, {}, 0, 4)
        seq = "TTACGTACC"
        genome = seq + "NNNN" + reverse_complement(seq)
        truth = {
            "bridge": (1, 8, "+", 0, genome[1:8]),
            "left_boundary": (2, 8, "+", 0, genome[2:8]),
            "right_boundary": (1, 7, "+", 0, genome[1:7]),
            "reverse": (14, 21, "-", 0, reverse_complement(genome[14:21])),
        }
        result = inspect_walk(case, ("a", "r", "b"), genome, truth, [(0, 2, 7)])
        self.assertEqual(result["estado"], "encontrado")
        self.assertEqual(result["ocurrencias_orientadas"], 2)
        forward, reverse = result["ocurrencias"]
        self.assertEqual(forward["segmento_central"], [2, 7])
        self.assertEqual([(x["inicio"], x["fin"]) for x in forward["segmentos_coordenadas"]],
                         [(0, 6), (2, 7), (3, 9)])
        self.assertEqual(reverse["segmento_central"], [15, 20])
        self.assertEqual([(x["inicio"], x["fin"]) for x in reverse["segmentos_coordenadas"]],
                         [(16, 22), (15, 20), (13, 19)])
        self.assertEqual([x["id"] for x in forward["lecturas_que_cruzan_ambos_flancos"]], ["bridge"])
        self.assertEqual([x["id"] for x in reverse["lecturas_que_cruzan_ambos_flancos"]], ["reverse"])
        self.assertEqual(forward["intervalos_repeticion_solapados"][0]["indice"], 0)
        absent = inspect_walk(case, ("a", "r", "b"), "A" * 30, {}, [])
        self.assertEqual(absent["estado"], "sin_coincidencia_exacta")

    def test_overlapping_middle_rejects_contradictory_bases(self):
        segments = {name: Segment(name, seq, len(seq)) for name, seq in
                    (("a", "TTACGT"), ("r", "ACGTA"), ("b", "CGTCCC"))}
        graph = Graph(segments, (Link("a", "+", "r", "+", "4M"),
                                 Link("r", "+", "b", "+", "4M")))
        case = EvidenceCase(graph, (), {}, {}, 0, 4)
        result = inspect_walk(case, ("a", "r", "b"), "TTACGTACC", {}, [])
        self.assertEqual(result["estado"], "no_evaluable")
        self.assertIn("solapamiento", result["motivo"])

    def test_middle_coverage_equal_and_zero_overlaps(self):
        for sequences, overlaps, assembled, central in (
                (("AAAC", "ACGT", "GTCC"), (2, 2), "AAACGTCC", [2, 6]),
                (("AAAA", "CG", "TTTT"), (0, 0), "AAAACGTTTT", [4, 6])):
            segments = {name: Segment(name, seq, len(seq))
                        for name, seq in zip(("a", "r", "b"), sequences)}
            graph = Graph(segments, (Link("a", "+", "r", "+", f"{overlaps[0]}M"),
                                     Link("r", "+", "b", "+", f"{overlaps[1]}M")))
            case = EvidenceCase(graph, (), {}, {}, 0, 2)
            result = inspect_walk(case, ("a", "r", "b"), assembled, {}, [])
            self.assertEqual(result["estado"], "encontrado")
            self.assertEqual(result["ocurrencias"][0]["segmento_central"], central)

    def test_truth_validation_and_gaf_origin(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "lecturas.fa").write_text(">r1\nAAAACGTTAA\n>r2\nAAAACGTTAA\n")
            (path / "verdad_lecturas.tsv").write_text(
                "id\tstart\tstrand\terrors\nr1\t0\t+\t0\nr2\t0\t+\t0\n")
            (path / "repeticiones.tsv").write_text("inicio\tfin\n4\t10\n")
            ref, genome, truth, intervals = load_synthetic_truth(path, self.case.reference)
            self.assertEqual((ref, intervals), ("ref", [(0, 4, 10)]))
            gaf = path / "reads.gaf"
            gaf.write_text("r1\t10\t0\t10\t+\t>a>r\t10\t0\t10\t10\t10\t1\n"
                           "r2\t10\t0\t10\t+\t>a>r\t10\t0\t10\t10\t10\t1\n")
            results = audit_synthetic_gaf(gaf, self.case, genome, truth)
            self.assertEqual([x["estado"] for x in results], ["compatible_origen"] * 2)
            moved = dict(truth)
            moved["r2"] = (1, 11, "+", 0, "AAAACGTTAA")
            self.assertEqual(audit_synthetic_gaf(gaf, self.case, genome, moved)[1]["estado"],
                             "incompatible_origen")
            (path / "verdad_lecturas.tsv").write_text(
                "id\tstart\tstrand\terrors\nr1\t0\t+\t1\nr2\t0\t+\t0\n")
            with self.assertRaisesRegex(ValueError, "inconsistentes"):
                load_synthetic_truth(path, self.case.reference)

    def test_pipeline_and_mismatched_case(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = os.environ.copy()
            env["PYTHONPATH"] = str(ROOT / "src")
            def run(script, *args):
                return subprocess.run([sys.executable, str(ROOT / "scripts" / script), *map(str, args)],
                                      env=env, text=True, capture_output=True, timeout=120)
            data, output = root / "data", root / "adaptado"
            result = run("preparar_grafos_sinteticos.py", "--salida", data,
                         "--train", "1", "--validacion", "1", "--prueba", "1")
            self.assertEqual(result.returncode, 0, result.stderr)
            source = data / "train/caso-0000"
            result = run("adaptar_evidencia_sintetica.py", "--caso", source, "--salida", output,
                         "--cobertura-unica", "4")
            self.assertEqual(result.returncode, 0, result.stderr)
            before = {path: path.read_bytes() for path in (*source.iterdir(), *output.iterdir())}
            result = run("analizar_recorridos_sinteticos.py", "--case-config", output / "case.json",
                         "--caso", source)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertGreater(len(report["zonas"]), 0)
            self.assertGreater(len(report["auditoria_gaf"]["alineamientos"]), 0)
            self.assertEqual(before, {path: path.read_bytes() for path in before})
            listing = root / "case-list.json"
            listing.write_text(json.dumps([str(output / "case.json")]))
            batch = run("resumir_conjunto_sintetico.py", "--conjunto", data,
                        "--case-list", listing, "--detalle")
            self.assertEqual(batch.returncode, 0, batch.stderr)
            summary = json.loads(batch.stdout)
            self.assertEqual(summary["resumen"]["casos"], 1)
            self.assertEqual(summary["casos"][0]["detalle"], report)
            self.assertEqual(summary["resumen"]["zonas"], len(report["zonas"]))
            walk_counts = {}
            for zone in report["zonas"]:
                for walk in zone["recorridos"]:
                    walk_counts[walk["estado"]] = walk_counts.get(walk["estado"], 0) + 1
            self.assertEqual(summary["resumen"]["estados_recorridos"], walk_counts)
            self.assertEqual(summary["resumen"]["gaf"], report["auditoria_gaf"]["resumen"])
            listing.write_text(json.dumps([str(output / "case.json"), str(output / "case.json")]))
            batch = run("resumir_conjunto_sintetico.py", "--conjunto", data, "--case-list", listing)
            self.assertNotEqual(batch.returncode, 0)
            self.assertIn("duplicadas", batch.stderr)
            listing.write_text(json.dumps([str(output / "case.json")]))
            missing = root / "sin-manifiesto"
            missing.mkdir()
            batch = run("resumir_conjunto_sintetico.py", "--conjunto", missing, "--case-list", listing)
            self.assertNotEqual(batch.returncode, 0)
            batch_output = root / "batch"
            result = run("adaptar_conjunto_sintetico.py", "--conjunto", data,
                         "--salida", batch_output, "--cobertura-unica", "4")
            self.assertEqual(result.returncode, 0, result.stderr)
            mixed_list = root / "mixed.json"
            mixed_list.write_text(json.dumps([
                str(batch_output / "validacion/caso-0000/case.json"),
                str(batch_output / "train/caso-0000/case.json")]))
            batch = run("resumir_conjunto_sintetico.py", "--conjunto", data, "--case-list", mixed_list)
            self.assertEqual(batch.returncode, 0, batch.stderr)
            combined = json.loads(batch.stdout)
            self.assertEqual([x["conjunto"] for x in combined["casos"]], ["validacion", "train"])
            self.assertEqual(combined["resumen"]["zonas"],
                             sum(x["resumen"]["zonas"] for x in combined["casos"]))
            self.assertEqual(combined["resumen"]["recorridos"],
                             sum(x["resumen"]["recorridos"] for x in combined["casos"]))
            second = root / "other.json"
            config = json.loads((output / "case.json").read_text())
            config["gfa"] = str(source / "grafo.gfa")
            config["gaf"] = str(output / "lecturas.gaf")
            config["reference"] = str(source / "genoma.fa")
            second.write_text(json.dumps(config))
            mixed_list.write_text(json.dumps([str(output / "case.json"), str(second)]))
            batch = run("resumir_conjunto_sintetico.py", "--conjunto", data, "--case-list", mixed_list)
            self.assertNotEqual(batch.returncode, 0)
            self.assertIn("más de una vez", batch.stderr)
            self.assertEqual(before, {path: path.read_bytes() for path in before})
            model = root / "model.zip"
            result = run("train.py", "--scenario", "evidence", "--case-config", output / "case.json",
                         "--timesteps", "1", "--output", model, "--device", "cpu")
            self.assertEqual(result.returncode, 0, result.stderr)
            listing = root / "case-list.json"
            listing.write_text(json.dumps([str(output / "case.json")]))
            batch = run("resumir_conjunto_sintetico.py", "--conjunto", data,
                        "--case-list", listing, "--modelo", model, "--presupuesto", "1",
                        "--semilla", "3", "--repeticiones-azar", "3")
            self.assertEqual(batch.returncode, 0, batch.stderr)
            batch_report = json.loads(batch.stdout)
            comparison = batch_report["resumen"]["comparacion_presupuesto"]
            self.assertEqual(comparison["presupuesto"], 1)
            self.assertEqual(comparison["politicas"]["azar"]["casos"], 1)
            self.assertIn("comparacion_presupuesto", batch_report["casos"][0])
            result = run("analizar_recorridos_sinteticos.py", "--case-config", output / "case.json",
                         "--caso", source, "--modelo", model, "--presupuesto", "2",
                         "--semilla", "3", "--repeticiones-azar", "3")
            self.assertEqual(result.returncode, 0, result.stderr)
            budget = json.loads(result.stdout)["comparacion_presupuesto"]
            self.assertEqual(budget["presupuesto"], 2)
            policies = budget["politicas"]
            self.assertEqual(policies["azar"]["episodios"], 3)
            result = run("comparar_politicas.py", model, "--scenario", "evidence",
                         "--case-config", output / "case.json", "--random-repeats", "3", "--seed", "3")
            self.assertEqual(result.returncode, 0, result.stderr)
            baseline = json.loads(result.stdout.splitlines()[-1])["politicas"]
            for name in ("dqn", "mayor_ambiguedad", "mayor_margen_lecturas",
                         "mayor_soporte_lecturas", "soporte_y_margen"):
                expected = [item["zona"] for item in
                            baseline[name]["casos"][0]["episodios"][0]["transiciones"][:2]]
                self.assertEqual(policies[name]["episodios_detalle"][0]["zonas"], expected)
            self.assertEqual(before, {path: path.read_bytes() for path in before})
            result = run("analizar_recorridos_sinteticos.py", "--case-config", output / "case.json",
                         "--caso", data / "validacion/caso-0001")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("no corresponde", result.stderr)


if __name__ == "__main__":
    unittest.main()
