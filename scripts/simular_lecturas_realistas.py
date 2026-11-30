"""Simula un genoma con repeticiones y sus lecturas cortas pareadas y largas."""

import argparse
import json
from pathlib import Path

from genrl.prototypes.synthetic.genome import random_genome
from genrl.prototypes.synthetic.realistic_reads import (
    escribir_fasta, escribir_fastq, simular_cortas, simular_largas)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", required=True, help="Directorio nuevo para los archivos")
    parser.add_argument("--semilla", type=int, default=1)
    parser.add_argument("--genoma", type=int, default=200000, help="Largo del genoma en bases")
    parser.add_argument("--repeticion", type=int, default=1500, help="Largo de cada repeticion")
    parser.add_argument("--copias", type=int, default=4, help="Copias por familia")
    parser.add_argument("--familias", type=int, default=3)
    parser.add_argument("--divergencia", type=float, default=0.02,
                        help="Probabilidad de cambiar cada base de una copia")
    parser.add_argument("--largo-corta", type=int, default=150)
    parser.add_argument("--cobertura-corta", type=float, default=30.0)
    parser.add_argument("--error-corta", type=float, default=0.002)
    parser.add_argument("--inserto", type=int, default=400, help="Largo medio del fragmento")
    parser.add_argument("--largo-minimo-larga", type=int, default=10000)
    parser.add_argument("--largo-medio-larga", type=int, default=15000)
    parser.add_argument("--cobertura-larga", type=float, default=20.0)
    parser.add_argument("--error-larga", type=float, default=0.03)
    argumentos = parser.parse_args()

    if argumentos.largo_minimo_larga > argumentos.genoma:
        parser.error("el genoma debe ser mas largo que --largo-minimo-larga")
    if (argumentos.familias * argumentos.copias * argumentos.repeticion > argumentos.genoma // 2):
        parser.error("las repeticiones no pueden ocupar mas de la mitad del genoma")

    carpeta = Path(argumentos.salida)
    try:
        carpeta.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        parser.error(f"el directorio de salida ya existe: {carpeta}; elige uno nuevo")

    genoma, intervalos = random_genome(
        argumentos.genoma, argumentos.semilla, argumentos.repeticion, argumentos.copias,
        argumentos.divergencia, argumentos.familias)
    escribir_fasta(carpeta / "genoma.fa", [("genoma", genoma)])
    with open(carpeta / "repeticiones.tsv", "w", encoding="ascii") as archivo:
        archivo.write("inicio\tfin\n")
        for inicio, fin in intervalos:
            archivo.write(f"{inicio}\t{fin}\n")

    pares = simular_cortas(genoma, argumentos.largo_corta, argumentos.cobertura_corta,
                           argumentos.error_corta, argumentos.inserto, semilla=argumentos.semilla)
    escribir_fastq(carpeta / "cortas_R1.fastq.gz",
                   [(f"{p['nombre']}/1", p["seq1"], p["cal1"]) for p in pares])
    escribir_fastq(carpeta / "cortas_R2.fastq.gz",
                   [(f"{p['nombre']}/2", p["seq2"], p["cal2"]) for p in pares])
    with open(carpeta / "cortas_verdad.tsv", "w", encoding="ascii") as archivo:
        archivo.write("id\tinicio\thebra\tlargo_fragmento\terrores\n")
        for p in pares:
            archivo.write(f"{p['nombre']}\t{p['inicio']}\t{p['hebra']}\t{p['largo_fragmento']}\t{p['errores']}\n")

    largas = simular_largas(genoma, argumentos.largo_minimo_larga, argumentos.largo_medio_larga,
                            argumentos.cobertura_larga, argumentos.error_larga,
                            semilla=argumentos.semilla)
    escribir_fasta(carpeta / "largas.fasta.gz", [(l["nombre"], l["secuencia"]) for l in largas])
    with open(carpeta / "largas_verdad.tsv", "w", encoding="ascii") as archivo:
        archivo.write("id\tinicio\thebra\tlargo_original\terrores\n")
        for l in largas:
            archivo.write(f"{l['nombre']}\t{l['inicio']}\t{l['hebra']}\t{l['largo_original']}\t{l['errores']}\n")

    resumen = {
        "parametros": {k: v for k, v in vars(argumentos).items() if k != "salida"},
        "pares_cortos": len(pares),
        "lecturas_largas": len(largas),
        "bases_largas": sum(len(l["secuencia"]) for l in largas),
    }
    with open(carpeta / "manifest.json", "w", encoding="ascii") as archivo:
        json.dump(resumen, archivo, indent=2)
    print(f"genoma: {len(genoma)} pb, {len(intervalos)} copias de repeticion")
    print(f"pares cortos: {len(pares)}  lecturas largas: {len(largas)}")
    print(f"archivos en {carpeta}")


if __name__ == "__main__":
    main()