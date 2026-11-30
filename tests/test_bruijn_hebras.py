import random
import tempfile
import unittest
from pathlib import Path

from genrl.bruijn.gfa import escribir_gfa
from genrl.bruijn.grafo import compactar_unitigs, construir_grafo, plegar_hebras
from genrl.bruijn.kmers import complemento_inverso, contar_kmers
from genrl.graph.gfa_parser import load_gfa

K = 15


def secuencia_al_azar(largo, semilla):
    azar = random.Random(semilla)
    return "".join(azar.choice("ACGT") for _ in range(largo))


def lecturas_de_ambas_hebras(genoma, largo=60, paso=10):
    lecturas = []
    for numero, inicio in enumerate(range(0, len(genoma) - largo + 1, paso)):
        lectura = genoma[inicio:inicio + largo]
        lecturas.append(lectura if numero % 2 == 0 else complemento_inverso(lectura))
    return lecturas


def unitigs_sin_plegar(genoma):
    conteo = contar_kmers(lecturas_de_ambas_hebras(genoma), K, ambas_hebras=True)
    return compactar_unitigs(construir_grafo(conteo, 1), K)


def armar(genoma):
    return plegar_hebras(*unitigs_sin_plegar(genoma))


def con_orientacion(segmentos, i, orientacion):
    return segmentos[i] if orientacion == "+" else complemento_inverso(segmentos[i])


def solapes_correctos(segmentos, enlaces):
    return all(con_orientacion(segmentos, i, oi)[-(K - 1):] == con_orientacion(segmentos, j, oj)[:K - 1]
               for i, oi, j, oj in enlaces)


class HebraInversaTest(unittest.TestCase):
    def test_complemento_inverso(self):
        self.assertEqual(complemento_inverso("AACG"), "CGTT")

    def test_ambas_hebras_cuenta_igual_un_kmer_y_su_inverso(self):
        conteo = contar_kmers(["ACGGTA"], 3, ambas_hebras=True)
        for kmer, veces in list(conteo.items()):
            self.assertEqual(conteo[complemento_inverso(kmer)], veces)

    def test_sin_plegar_cada_tramo_aparece_dos_veces(self):
        genoma = secuencia_al_azar(300, 1)
        segmentos, _ = unitigs_sin_plegar(genoma)
        self.assertEqual(sum(len(s) for s in segmentos), 2 * len(genoma))

    def test_plegado_deja_un_solo_unitig(self):
        genoma = secuencia_al_azar(300, 1)
        segmentos, enlaces = armar(genoma)
        self.assertEqual(len(segmentos), 1)
        self.assertIn(segmentos[0], (genoma, complemento_inverso(genoma)))
        self.assertEqual(enlaces, [])

    def test_repeticion_directa_queda_con_enlaces_positivos(self):
        repeticion = secuencia_al_azar(40, 1)
        genoma = (secuencia_al_azar(60, 2) + repeticion + secuencia_al_azar(60, 4)
                  + secuencia_al_azar(80, 9) + secuencia_al_azar(60, 3) + repeticion
                  + secuencia_al_azar(60, 5))
        segmentos, enlaces = armar(genoma)
        self.assertEqual(len(segmentos), 4)
        self.assertEqual(len(enlaces), 4)
        self.assertTrue(all(oi == "+" and oj == "+" for _, oi, _, oj in enlaces))
        self.assertTrue(solapes_correctos(segmentos, enlaces))
        self.assertTrue(repeticion in segmentos or complemento_inverso(repeticion) in segmentos)

    def test_repeticion_invertida_genera_enlaces_con_menos(self):
        repeticion = secuencia_al_azar(40, 1)
        genoma = (secuencia_al_azar(60, 2) + repeticion + secuencia_al_azar(60, 4)
                  + secuencia_al_azar(80, 9) + secuencia_al_azar(60, 3)
                  + complemento_inverso(repeticion) + secuencia_al_azar(60, 5))
        segmentos, enlaces = armar(genoma)
        self.assertTrue(any("-" in (oi, oj) for _, oi, _, oj in enlaces))
        self.assertTrue(solapes_correctos(segmentos, enlaces))

    def test_gfa_con_orientaciones_lo_lee_load_gfa(self):
        repeticion = secuencia_al_azar(40, 1)
        genoma = (secuencia_al_azar(60, 2) + repeticion + secuencia_al_azar(60, 4)
                  + secuencia_al_azar(80, 9) + secuencia_al_azar(60, 3)
                  + complemento_inverso(repeticion) + secuencia_al_azar(60, 5))
        segmentos, enlaces = armar(genoma)
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "grafo.gfa"
            escribir_gfa(ruta, segmentos, enlaces, K)
            grafo = load_gfa(ruta)
        self.assertEqual(len(grafo.segments), len(segmentos))
        self.assertEqual(len(grafo.links), len(enlaces))
        self.assertTrue(any("-" in (l.source_orientation, l.target_orientation) for l in grafo.links))


if __name__ == "__main__":
    unittest.main()