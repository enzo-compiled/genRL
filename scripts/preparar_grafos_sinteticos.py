"""Prepara conjuntos sintéticos locales con verdad separada y grafos GFA."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path

from genrl.bruijn.gfa import escribir_gfa
from genrl.bruijn.grafo import compactar_unitigs, construir_grafo, plegar_hebras
from genrl.bruijn.kmers import contar_kmers
from genrl.prototypes.synthetic.genome import random_genome
from genrl.prototypes.synthetic.reads import simulate_reads, write_fasta, write_truth


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", required=True, help="Directorio nuevo para los conjuntos")
    parser.add_argument("--semilla", type=int, default=1)
    parser.add_argument("--train", type=int, default=3, help="Número de genomas de entrenamiento")
    parser.add_argument("--validacion", type=int, default=1, help="Número de genomas de validación")
    parser.add_argument("--prueba", type=int, default=1, help="Número de genomas de prueba")
    parser.add_argument("--genoma", type=int, default=2000, help="Longitud del genoma en bases")
    parser.add_argument("--repeticion", type=int, default=100, help="Longitud de cada repetición")
    parser.add_argument("--copias", type=int, default=3)
    parser.add_argument("--familias", type=int, default=1,
                        help="Número de familias de repeticiones por genoma")
    parser.add_argument("--divergencia", type=float, default=0.0)
    parser.add_argument("--lectura", type=int, default=100, help="Longitud de lectura en bases")
    parser.add_argument("--cobertura", type=float, default=8.0, help="Cobertura simulada antes de filtrar hebras")
    parser.add_argument("--error", type=float, default=0.0, help="Probabilidad de sustitución por base")
    parser.add_argument("--k", type=int, default=21)
    parser.add_argument("--minimo", type=int, default=2, help="Frecuencia mínima del k-mer")
    parser.add_argument("--ambas-hebras", action="store_true",
                        help="Usar lecturas de las dos hebras y plegar el grafo (enlaces con orientación)")
    args = parser.parse_args()

    if args.semilla < 0 or min(args.train, args.validacion, args.prueba) < 1:
        parser.error("la semilla debe ser no negativa y cada conjunto necesita al menos un genoma")
    if (args.genoma <= 0 or args.repeticion <= 0 or args.copias < 2 or args.familias < 1
            or args.familias * args.copias * args.repeticion > args.genoma // 2):
        parser.error("parámetros de genoma o repeticiones inválidos")
    if not 2 <= args.k <= args.lectura <= args.genoma or args.minimo < 1:
        parser.error("se requiere 2 <= k <= lectura <= genoma y minimo >= 1")
    if (not math.isfinite(args.cobertura) or args.cobertura <= 0
            or not math.isfinite(args.error) or not 0 <= args.error <= 1
            or not math.isfinite(args.divergencia) or not 0 <= args.divergencia <= 1):
        parser.error("cobertura, error o divergencia inválidos")

    root = Path(args.salida)
    try:
        root.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        parser.error(f"el directorio de salida ya existe: {root}; elige uno nuevo")

    settings = vars(args).copy()
    del settings["salida"]
    cases = []
    index = 0
    for split, count in (("train", args.train), ("validacion", args.validacion), ("prueba", args.prueba)):
        for _ in range(count):
            seed = args.semilla + index
            case_name = f"caso-{index:04d}"
            directory = root / split / case_name
            directory.mkdir(parents=True)
            genome, intervals = random_genome(
                args.genoma, seed, repeat_length=args.repeticion,
                repeat_copies=args.copias, repeat_divergence=args.divergencia,
                repeat_families=args.familias,
            )
            reads = simulate_reads(genome, args.lectura, args.cobertura, args.error, seed)
            forward = reads if args.ambas_hebras else [read for read in reads if read[3] == "+"]
            counts = contar_kmers((read[1] for read in forward), args.k, args.ambas_hebras)
            graph = construir_grafo(counts, args.minimo)
            if not graph:
                raise ValueError(
                    f"{split}/{case_name}: no hay k-mers tras el filtrado; "
                    f"la salida parcial está en {root}"
                )
            sequences, links = compactar_unitigs(graph, args.k)
            if args.ambas_hebras:
                sequences, links = plegar_hebras(sequences, links)
            write_fasta(directory / "genoma.fa", [("genoma", genome)])
            write_fasta(directory / "lecturas.fa", [(read[0], read[1]) for read in forward])
            write_truth(directory / "verdad_lecturas.tsv", forward)
            (directory / "repeticiones.tsv").write_text(
                "inicio\tfin\n" + "".join(f"{start}\t{end}\n" for start, end in intervals),
                encoding="ascii",
            )
            escribir_gfa(directory / "grafo.gfa", sequences, links, args.k)
            outgoing, incoming = Counter(), Counter()
            for link in links:
                if len(link) == 2:
                    source, target = (link[0], "+"), (link[1], "+")
                else:
                    source, target = (link[0], link[1]), (link[2], link[3])
                outgoing[source] += 1
                incoming[target] += 1
            cases.append({
                "conjunto": split, "directorio": f"{split}/{case_name}",
                "semilla_genoma": seed, "semilla_lecturas": seed,
                "lecturas_simuladas": len(reads), "lecturas_hebra_positiva": len(forward),
                "cobertura_hebra_positiva": len(forward) * args.lectura / args.genoma,
                "kmers_distintos": len(counts),
                "kmers_conservados": sum(value >= args.minimo for value in counts.values()),
                "unitigs": len(sequences), "enlaces": len(links),
                "unitigs_con_multiples_salidas": sum(degree > 1 for degree in outgoing.values()),
                "unitigs_con_multiples_entradas": sum(degree > 1 for degree in incoming.values()),
            })
            index += 1
    manifest = {
        "version": 1,
        "parametros": settings,
        "convencion": ("Se usan lecturas de ambas hebras y el grafo se pliega (enlaces con orientación)."
                       if args.ambas_hebras else "Solo se guardan y usan lecturas simuladas de hebra positiva."),
        "coordenadas": "0-based, semiabiertas",
        "casos": cases,
    }
    (root / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Preparados {len(cases)} casos en {root}")


if __name__ == "__main__":
    main()
