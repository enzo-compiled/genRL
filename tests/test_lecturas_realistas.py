import random
import unittest

from genrl.prototypes.synthetic.realistic_reads import simular_cortas, simular_largas
from genrl.prototypes.synthetic.reads import reverse_complement


def genoma_al_azar(largo, semilla):
    azar = random.Random(semilla)
    return "".join(azar.choice("ACGT") for _ in range(largo))


class LecturasRealistasTest(unittest.TestCase):
    def test_cortas_sin_error_vienen_del_genoma(self):
        genoma = genoma_al_azar(5000, 1)
        pares = simular_cortas(genoma, largo_lectura=100, cobertura=5, error=0.0)
        self.assertGreater(len(pares), 0)
        for par in pares:
            inicio, largo_fragmento = par["inicio"], par["largo_fragmento"]
            izquierda = genoma[inicio:inicio + 100]
            derecha = reverse_complement(genoma[inicio + largo_fragmento - 100:inicio + largo_fragmento])
            if par["hebra"] == "+":
                self.assertEqual((par["seq1"], par["seq2"]), (izquierda, derecha))
            else:
                self.assertEqual((par["seq1"], par["seq2"]), (derecha, izquierda))
            self.assertEqual(len(par["cal1"]), len(par["seq1"]))
            self.assertEqual(par["errores"], 0)

    def test_cortas_usan_las_dos_hebras_y_tienen_errores(self):
        genoma = genoma_al_azar(5000, 2)
        pares = simular_cortas(genoma, largo_lectura=100, cobertura=10, error=0.01)
        self.assertEqual({p["hebra"] for p in pares}, {"+", "-"})
        self.assertGreater(sum(p["errores"] for p in pares), 0)

    def test_cortas_cobertura_aproximada(self):
        genoma = genoma_al_azar(10000, 3)
        pares = simular_cortas(genoma, largo_lectura=100, cobertura=20, error=0.0)
        bases = sum(len(p["seq1"]) + len(p["seq2"]) for p in pares)
        self.assertAlmostEqual(bases / len(genoma), 20, delta=0.5)

    def test_largas_respetan_largo_minimo_y_hebras(self):
        genoma = genoma_al_azar(30000, 4)
        lecturas = simular_largas(genoma, largo_minimo=3000, largo_medio=5000, cobertura=10, error=0.0)
        self.assertEqual({l["hebra"] for l in lecturas}, {"+", "-"})
        for lectura in lecturas:
            self.assertGreaterEqual(lectura["largo_original"], 3000)
            original = genoma[lectura["inicio"]:lectura["inicio"] + lectura["largo_original"]]
            esperado = original if lectura["hebra"] == "+" else reverse_complement(original)
            self.assertEqual(lectura["secuencia"], esperado)

    def test_largas_con_error_tienen_indels(self):
        genoma = genoma_al_azar(30000, 5)
        lecturas = simular_largas(genoma, largo_minimo=3000, largo_medio=5000, cobertura=5, error=0.05)
        cambian_de_largo = [l for l in lecturas if len(l["secuencia"]) != l["largo_original"]]
        self.assertGreater(len(cambian_de_largo), 0)
        tasa = sum(l["errores"] for l in lecturas) / sum(l["largo_original"] for l in lecturas)
        self.assertAlmostEqual(tasa, 0.05, delta=0.01)

    def test_misma_semilla_da_lo_mismo(self):
        genoma = genoma_al_azar(5000, 6)
        self.assertEqual(simular_cortas(genoma, 100, 3, 0.01, semilla=7),
                         simular_cortas(genoma, 100, 3, 0.01, semilla=7))

    def test_parametros_invalidos(self):
        genoma = genoma_al_azar(1000, 8)
        with self.assertRaises(ValueError):
            simular_largas(genoma, largo_minimo=5000)
        with self.assertRaises(ValueError):
            simular_cortas(genoma, largo_lectura=5000)


if __name__ == "__main__":
    unittest.main()