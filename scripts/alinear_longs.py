"""Alinea lecturas largas (FASTA) contra un grafo GFA y escribe un GAF."""

import argparse
import csv
from pathlib import Path

from genrl.bruijn.alinear import (alinear_lectura, construir_indice, construir_siguientes,
                                  leer_fasta_con_nombres, linea_gaf)
from genrl.bruijn.kmers import complemento_inverso
from genrl.graph.gfa_parser import load_gfa, valid_name


def posiciones_en_genoma(secuencia, genoma):
    posiciones = []
    for version in {secuencia, complemento_inverso(secuencia)}:
        inicio = genoma.find(version)
        while inicio != -1:
            posiciones.append(inicio)
            inicio = genoma.find(version, inicio + 1)
    return posiciones


def evaluar(alineamientos, grafo, ruta_verdad, ruta_genoma):
    genoma = next(leer_fasta_con_nombres(ruta_genoma))[1]
    with open(ruta_verdad, encoding="ascii") as archivo:
        verdad = {fila["id"]: (int(fila["inicio"]), int(fila["largo_original"]))
                  for fila in csv.DictReader(archivo, delimiter="\t")}
    cache = {}
    consistentes = 0
    segmentos_malos = 0
    for alineamiento in alineamientos:
        inicio, largo = verdad[alineamiento["nombre"]]
        malos = 0
        for segmento, _ in alineamiento["recorrido"]:
            if segmento not in cache:
                secuencia = grafo.segments[segmento].sequence
                cache[segmento] = [(p, p + len(secuencia)) for p in posiciones_en_genoma(secuencia, genoma)]
            if not any(p < inicio + largo and fin > inicio for p, fin in cache[segmento]):
                malos += 1
        segmentos_malos += malos
        consistentes += malos == 0
    return consistentes, segmentos_malos


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gfa", required=True, help="Grafo GFA (con secuencias)")
    parser.add_argument("--largas", required=True, help="Lecturas largas FASTA (puede ser .gz)")
    parser.add_argument("--salida", required=True, help="Archivo GAF nuevo")
    parser.add_argument("--ka", type=int, default=17, help="Largo de los k-mers usados como anclas")
    parser.add_argument("--verdad", help="largas_verdad.tsv (solo para evaluar con datos sintéticos)")
    parser.add_argument("--genoma", help="genoma.fa (solo para evaluar con datos sintéticos)")
    argumentos = parser.parse_args()
    if argumentos.ka < 8:
        parser.error("--ka debe ser al menos 8")
    if bool(argumentos.verdad) != bool(argumentos.genoma):
        parser.error("--verdad y --genoma se usan juntos")
    salida = Path(argumentos.salida)
    if salida.exists():
        parser.error(f"la salida ya existe: {salida}; elige una ruta nueva")

    grafo = load_gfa(argumentos.gfa)
    indice = construir_indice(grafo, argumentos.ka)
    siguientes = construir_siguientes(grafo)
    leidas = 0
    alineamientos = []
    for nombre, secuencia in leer_fasta_con_nombres(argumentos.largas):
        leidas += 1
        if not valid_name(nombre):
            continue
        alineamiento = alinear_lectura(nombre, secuencia, grafo, indice, siguientes, argumentos.ka)
        if alineamiento is not None:
            alineamientos.append(alineamiento)

    salida.parent.mkdir(parents=True, exist_ok=True)
    with open(salida, "w", encoding="ascii") as archivo:
        for alineamiento in alineamientos:
            archivo.write(linea_gaf(alineamiento) + "\n")

    cruzan = sum(len(a["recorrido"]) >= 2 for a in alineamientos)
    print(f"lecturas: {leidas}  alineadas: {len(alineamientos)}  cruzan al menos un enlace: {cruzan}")
    if argumentos.verdad:
        buenas, segmentos_malos = evaluar(alineamientos, grafo, argumentos.verdad, argumentos.genoma)
        print(f"recorridos coherentes con el origen real: {buenas} de {len(alineamientos)} "
              f"(segmentos fuera de lugar: {segmentos_malos})")
    print(f"guardado en {salida}")


if __name__ == "__main__":
    main()