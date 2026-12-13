import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "exportar_resultados_200k", ROOT / "scripts/exportar_resultados_200k.py")
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)


class ExportResultsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.train = {101: "train/101"}
        self.validation = {305: "validacion/305"}
        self.graph = "validacion/305/grafo_30000.gfa"
        self.write("train/101/resumen.csv", "lecturas,cobertura\n30000,22.5\n")
        for name in ("inventario_30000.json", "simplicidad_30000.json",
                     "simplicidad_vecindad_30000.json", "validacion_lecturas.json"):
            self.write(f"train/101/{name}", "{}")
        self.write_json("train/101/evaluacion_topologica_30000.json", {
            "esperadas": 3, "detectadas": 3, "coincidentes": 3, "registros_duplicados": 0,
            "precision_topologica": 1.0, "exhaustividad_topologica": 1.0,
            "faltantes": [], "adicionales": [], "vecindades_discrepantes": []})
        self.write("validacion/305/validacion_lecturas.json", "{}")
        self.write("checkpoints/prioridad-topologica-01/entrenamiento.json", "{}")
        episode = {"presupuesto": 2, "producto_medio_prefijo": 2, "inversiones": 0,
                   "pares_comparables": 1, "fraccion_inversiones": 0, "recorrido_completo": True}
        self.write_json("outputs/prioridad-topologica-validacion-01.json", {
            "casos": [{"grafo": self.graph, "politicas": {"dqn": {"episodios": [episode]}}}]})
        self.bridge = {"entradas": {"gfa": self.graph}, "lecturas_totales": 1, "alineamientos": 1,
                       "lecturas_con_alineamiento": 1, "bifurcaciones_orientadas": 3,
                       "zonas_con_puente_propuesto": 2, "zonas_con_puente_consistente_origen": 1,
                       "flanco_pb": 20, "presupuesto": 2,
                       "estados_propuestas_zona_lectura": {"consistente_origen": 2},
                       "comparacion_prefijos": {"dqn": {"episodios_detalle": [
                           {"zonas": 2, "con_puente_propuesto": 2,
                            "con_puente_consistente_origen": 1}]}}}
        self.write_json("outputs/puentes-largas-validacion-305-v2.json", self.bridge)

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def write_json(self, name, content):
        self.write(name, json.dumps(content))

    def run_export(self):
        with patch.object(exporter, "ROOT", self.root), patch.object(exporter, "TRAIN", self.train), \
                patch.object(exporter, "VALIDATION", self.validation):
            exporter.export(self.root / "resultados")

    def test_tables_originals_and_no_overwrite(self):
        self.run_export()
        result = self.root / "resultados"
        with (result / "puentes_episodios.csv").open(newline="", encoding="utf-8") as file:
            row = next(csv.DictReader(file))
        self.assertEqual((row["semilla"], row["politica"], row["con_puente_consistente_origen"]),
                         ("305", "dqn", "1"))
        manifest = json.loads((result / "manifiesto.json").read_text())
        for item in manifest["archivos_originales"]:
            copy = result / item["copia"]
            self.assertEqual(copy.read_bytes(), (self.root / item["origen"]).read_bytes())
            self.assertEqual(hashlib.sha256(copy.read_bytes()).hexdigest(), item["sha256"])
        with self.assertRaises(FileExistsError):
            self.run_export()

    def test_rejects_mismatched_budget_before_creating_output(self):
        self.bridge["comparacion_prefijos"]["dqn"]["episodios_detalle"][0]["zonas"] = 1
        self.write_json("outputs/puentes-largas-validacion-305-v2.json", self.bridge)
        with self.assertRaises(ValueError):
            self.run_export()
        self.assertFalse((self.root / "resultados").exists())


if __name__ == "__main__":
    unittest.main()
