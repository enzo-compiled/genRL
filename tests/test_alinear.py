import random
import tempfile
import unittest
from pathlib import Path

from genrl.bruijn.alinear import (alinear_lectura, construir_indice, construir_siguientes,
                                  linea_gaf)
from genrl.bruijn.gfa import escribir_gfa
from genrl.bruijn.grafo import compactar_unitigs, construir_grafo, plegar_hebras
from genrl.bruijn.kmers import complemento_inverso, contar_kmers
from genrl.graph.alignment_parser import load_gaf
from genrl.graph.walk_validation import validate_walk
from genrl.graph.gfa_parser import load_gfa
from genrl.prototypes.synthetic.realistic_reads import simular_largas

K = 21
KA = 15


def secuencia_al_azar(largo, semilla):
    azar = random.Random(semilla)
    return "".join(azar.choice("ACGT") for _ in range(largo))


def crear_genoma():
    repeticion = secuencia_al_azar(200, 1)
    return (secuencia_al_azar(400, 2) + repeticion + secuencia_al_azar(400, 3)
            + secuencia_al_azar(100, 4) + secuencia_al_azar(400, 5) + repeticion
            + secuencia_al_azar(400, 6))


def lecturas_de_ambas_hebras(genoma, largo=100, paso=10):
    lecturas = []
    for numero, inicio in enumerate(range(0, len(genoma) - largo + 1, paso)):
        lectura = genoma[inicio:inicio + largo]
        lecturas.append(lectura if numero % 2 == 0 else complemento_inverso(lectura))
    return lecturas


def posiciones(secuencia, genoma):
    encontradas = []
    for version in {secuencia, complemento_inverso(secuencia)}:
        inicio = genoma.find(version)
        while inicio != -1:
            encontradas.append((inicio, inicio + len(secuencia)))
            inicio = genoma.find(version, inicio + 1)
    return encontradas


class AlinearTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.genoma = crear_genoma()
        conteo = contar_kmers(lecturas_de_ambas_hebras(cls.genoma), K, ambas_hebras=True)
        segmentos, enlaces = plegar_hebras(*compactar_unitigs(construir_grafo(conteo, 1), K))
        cls.carpeta = tempfile.TemporaryDirectory()
        cls.ruta_gfa = Path(cls.carpeta.name) / "grafo.gfa"
        escribir_gfa(cls.ruta_gfa, segmentos, enlaces, K)
        cls.grafo = load_gfa(cls.ruta_gfa)
        cls.indice = construir_indice(cls.grafo, KA)
        cls.siguientes = construir_siguientes(cls.grafo)
        largas = simular_largas(cls.genoma, largo_minimo=600, largo_medio=900,
                                cobertura=8, error=0.03, semilla=3)
        cls.resultados = []
        for lectura in largas:
            alineamiento = alinear_lectura(lectura["nombre"], lectura["secuencia"], cls.grafo,
                                           cls.indice, cls.siguientes, KA)
            cls.resultados.append((lectura, alineamiento))

    @classmethod
    def tearDownClass(cls):
        cls.carpeta.cleanup()

    def test_se_alinean_casi_todas_las_lecturas(self):
        alineadas = [a for _, a in self.resultados if a is not None]
        self.assertGreaterEqual(len(alineadas), 0.9 * len(self.resultados))

    def test_los_recorridos_coinciden_con_el_origen_real(self):
        for lectura, alineamiento in self.resultados:
            if alineamiento is None:
                continue
            inicio, fin = lectura["inicio"], lectura["inicio"] + lectura["largo_original"]
            for segmento, _ in alineamiento["recorrido"]:
                secuencia = self.grafo.segments[segmento].sequence
                self.assertTrue(any(p < fin and f > inicio for p, f in posiciones(secuencia, self.genoma)),
                                f"{lectura['nombre']}: {segmento} fuera de lugar")

    def test_hay_lecturas_que_cruzan_enlaces(self):
        largos = [len(a["recorrido"]) for _, a in self.resultados if a is not None]
        self.assertGreater(max(largos), 2)

    def test_la_hebra_del_gaf_distingue_las_dos_hebras(self):
        pares = {(l["hebra"], a["hebra"]) for l, a in self.resultados if a is not None}
        self.assertEqual(len(pares), 2)
        self.assertEqual(len({verdadera for verdadera, _ in pares}), 2)
        self.assertEqual(len({alineada for _, alineada in pares}), 2)

    def test_el_gaf_lo_acepta_el_lector_del_repo(self):
        alineamientos = [a for _, a in self.resultados if a is not None]
        ruta_gaf = Path(self.carpeta.name) / "largas.gaf"
        ruta_gaf.write_text("".join(linea_gaf(a) + "\n" for a in alineamientos), encoding="ascii")
        leidos = load_gaf(ruta_gaf, self.grafo)
        self.assertEqual(len(leidos), len(alineamientos))
        for leido in leidos:
            validate_walk(self.grafo, leido)


if __name__ == "__main__":
    unittest.main()