"""Enumera bifurcaciones orientadas y sus vecinos inmediatos de un GFA."""

import argparse
import json
from pathlib import Path
import sys

from genrl.graph.branch_inventory import inventory_branches
from genrl.graph.gfa_parser import load_gfa


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gfa", help="Archivo GFA del grafo de lecturas cortas")
    parser.add_argument("--salida", help="Archivo JSON nuevo; sin este argumento se imprime en stdout")
    args = parser.parse_args()
    try:
        graph = load_gfa(args.gfa)
        branches = inventory_branches(graph)
        report = {
            "grafo": str(Path(args.gfa)),
            "criterio": "segmento orientado con al menos dos destinos orientados distintos",
            "radio_vecindad": 1,
            "segmentos": len(graph.segments),
            "enlaces_gfa": len(graph.links),
            "bifurcaciones_orientadas": len(branches),
            "bifurcaciones": branches,
        }
        text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.salida:
            with Path(args.salida).open("x", encoding="utf-8") as output:
                output.write(text)
            print(f"Bifurcaciones orientadas: {len(branches)}; informe: {args.salida}", file=sys.stderr)
        else:
            print(text, end="")
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
