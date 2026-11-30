"""Lecturas sinteticas mas parecidas a las reales: cortas pareadas (tipo Illumina)
y largas (tipo ONT corregido)."""

import gzip
import math
import random

from genrl.prototypes.synthetic.reads import reverse_complement

BASES = "ACGT"


def _otra_base(base, azar):
    return azar.choice([b for b in BASES if b != base])


def _corta_con_errores(secuencia, error, azar):
    largo = len(secuencia)
    bases = list(secuencia)
    calidad = []
    errores = 0
    for posicion in range(largo):
        probabilidad = min(1.0, error * (0.5 + posicion / largo))
        if azar.random() < probabilidad:
            bases[posicion] = _otra_base(bases[posicion], azar)
            errores += 1
            puntaje = 8
        else:
            puntaje = round(-10 * math.log10(max(probabilidad, 1e-4)))
            puntaje = min(max(puntaje, 2), 40)
        calidad.append(chr(33 + puntaje))
    return "".join(bases), "".join(calidad), errores


def simular_cortas(genoma, largo_lectura=150, cobertura=30.0, error=0.002,
                   inserto_medio=400, inserto_desviacion=50, semilla=1):

    if not 2 <= largo_lectura <= len(genoma):
        raise ValueError("largo_lectura debe estar entre 2 y el largo del genoma")
    if cobertura <= 0 or not 0 <= error <= 1 or inserto_medio < largo_lectura:
        raise ValueError("cobertura, error o inserto invalidos")
    azar = random.Random(semilla)
    cantidad = max(1, round(cobertura * len(genoma) / (2 * largo_lectura)))
    pares = []
    for i in range(cantidad):
        largo_fragmento = round(azar.gauss(inserto_medio, inserto_desviacion))
        largo_fragmento = min(max(largo_fragmento, largo_lectura), len(genoma))
        inicio = azar.randrange(0, len(genoma) - largo_fragmento + 1)
        fragmento = genoma[inicio:inicio + largo_fragmento]
        hebra = azar.choice("+-")
        if hebra == "-":
            fragmento = reverse_complement(fragmento)
        seq1, cal1, errores1 = _corta_con_errores(fragmento[:largo_lectura], error, azar)
        seq2, cal2, errores2 = _corta_con_errores(
            reverse_complement(fragmento)[:largo_lectura], error, azar)
        pares.append({"nombre": f"par{i}", "seq1": seq1, "cal1": cal1,
                      "seq2": seq2, "cal2": cal2, "inicio": inicio, "hebra": hebra,
                      "largo_fragmento": largo_fragmento, "errores": errores1 + errores2})
    return pares


def _larga_con_errores(original, error, fraccion_sustituciones, azar):
    resultado = []
    errores = 0
    for base in original:
        if azar.random() >= error:
            resultado.append(base)
            continue
        errores += 1
        tipo = azar.random()
        if tipo < fraccion_sustituciones:
            resultado.append(_otra_base(base, azar))
        elif tipo < fraccion_sustituciones + (1 - fraccion_sustituciones) / 2:
            resultado.append(base)
            resultado.append(azar.choice(BASES))  # insercion
        # en otro caso: delecion, no se agrega la base
    return "".join(resultado), errores


def simular_largas(genoma, largo_minimo=10000, largo_medio=15000, cobertura=20.0,
                   error=0.03, fraccion_sustituciones=0.3, semilla=1):
    if largo_minimo > len(genoma):
        raise ValueError("el genoma es mas corto que largo_minimo")
    if largo_medio <= largo_minimo or cobertura <= 0:
        raise ValueError("largo_medio debe superar a largo_minimo y la cobertura ser positiva")
    if not 0 <= error <= 1 or not 0 <= fraccion_sustituciones <= 1:
        raise ValueError("error o fraccion_sustituciones invalidos")
    azar = random.Random(semilla)
    bases_objetivo = cobertura * len(genoma)
    lecturas = []
    total = 0
    while total < bases_objetivo:
        largo = round(largo_minimo + azar.expovariate(1 / (largo_medio - largo_minimo)))
        largo = min(largo, len(genoma))
        inicio = azar.randrange(0, len(genoma) - largo + 1)
        secuencia, errores = _larga_con_errores(
            genoma[inicio:inicio + largo], error, fraccion_sustituciones, azar)
        hebra = azar.choice("+-")
        if hebra == "-":
            secuencia = reverse_complement(secuencia)
        lecturas.append({"nombre": f"larga{len(lecturas)}", "secuencia": secuencia,
                         "inicio": inicio, "hebra": hebra, "largo_original": largo,
                         "errores": errores})
        total += largo
    return lecturas


def _abrir_escritura(ruta):
    if str(ruta).endswith(".gz"):
        return gzip.open(ruta, "wt", encoding="ascii")
    return open(ruta, "w", encoding="ascii")


def escribir_fastq(ruta, registros):
    with _abrir_escritura(ruta) as archivo:
        for nombre, secuencia, calidad in registros:
            archivo.write(f"@{nombre}\n{secuencia}\n+\n{calidad}\n")


def escribir_fasta(ruta, registros):
    with _abrir_escritura(ruta) as archivo:
        for nombre, secuencia in registros:
            archivo.write(f">{nombre}\n{secuencia}\n")