"""Agrupa bifurcaciones por producto de entradas y salidas, sin resolver caminos."""

import argparse
import json
from pathlib import Path
import sys

from genrl.graph.branch_simplicity import group_by_simplicity
from genrl.graph.gfa_parser import load_gfa


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gfa", help="Archivo GFA del grafo de lecturas cortas")
    parser.add_argument("--salida", help="Archivo JSON nuevo; sin este argumento se imprime en stdout")
    args = parser.parse_args()
    try:
        graph = load_gfa(args.gfa)
        result = group_by_simplicity(graph)
        report = {
            "grafo": str(Path(args.gfa)),
            "criterio": "entradas orientadas distintas × salidas orientadas distintas",
            "interpretacion": "menor producto primero; dentro de cada grupo no hay prioridad definida",
            "bifurcaciones_orientadas": sum(group["cantidad"] for group in result["grupos"])
            + result["cantidad_sin_puntuacion"],
            **result,
        }
        text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.salida:
            with Path(args.salida).open("x", encoding="utf-8") as output:
                output.write(text)
            print(f"Bifurcaciones: {report['bifurcaciones_orientadas']}; "
                  f"sin puntuación: {result['cantidad_sin_puntuacion']}; informe: {args.salida}",
                  file=sys.stderr)
        else:
            print(text, end="")
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
