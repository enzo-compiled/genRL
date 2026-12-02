"""Compara puentes locales propuestos con el origen sintético y órdenes guardados."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from genrl.reference.long_bridge_audit import audit_bridges, load_inputs, summarize_policy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("gfa", "gaf", "largas", "verdad", "genoma", "ranking", "salida"):
        parser.add_argument("--" + option, required=True)
    parser.add_argument("--flanco", type=int, default=20)
    parser.add_argument("--presupuesto", type=int, default=20)
    args = parser.parse_args()
    if args.flanco < 1 or args.presupuesto < 1:
        parser.error("flanco y presupuesto deben ser positivos")
    try:
        graph, reads, truth, genome, alignments = load_inputs(
            args.gfa, args.gaf, args.largas, args.verdad, args.genoma)
        zones = audit_bridges(graph, alignments, reads, truth, genome, args.flanco)
        with Path(args.ranking).open(encoding="utf-8") as file:
            ranking = json.load(file)
        matches = [case for case in ranking["casos"] if Path(case["grafo"]).resolve() == Path(args.gfa).resolve()]
        if len(matches) != 1:
            raise ValueError("El ranking debe contener exactamente una entrada para este GFA")
        policies = {}
        for name, policy in matches[0]["politicas"].items():
            orders = [[item["zona"] for item in episode["orden"]] for episode in policy["episodios"]]
            policies[name] = summarize_policy(zones, orders, args.presupuesto)
        if not policies or len({policy["zonas_por_prefijo"] for policy in policies.values()}) != 1:
            raise ValueError("Las políticas deben tener prefijos del mismo tamaño")
        states = Counter(record["estado"] for records in zones.values() for record in records)
        report = {
            "entradas": {name: getattr(args, name) for name in
                         ("gfa", "gaf", "largas", "verdad", "genoma", "ranking")},
            "flanco_pb": args.flanco, "presupuesto": args.presupuesto,
            "lecturas_totales": len(reads), "alineamientos": len(alignments),
            "lecturas_con_alineamiento": len({a.query for a in alignments}),
            "bifurcaciones_orientadas": len(zones),
            "zonas_con_puente_propuesto": sum(bool(r) for r in zones.values()),
            "zonas_con_puente_consistente_origen": sum(
                any(item["estado"] == "consistente_origen" for item in records) for records in zones.values()),
            "estados_propuestas_zona_lectura": dict(states),
            "comparacion_prefijos": policies, "zonas": zones,
            "limites": ("Puentes candidatos calculados desde coordenadas GAF aproximadas, no alineación base a base. "
                        "Consistencia significa coincidencia exacta local en el intervalo y hebra simulados; "
                        "no demuestra mapeo único ni resolución. Sin coincidencia es no evaluable. "
                        "Una lectura puede contar varias veces por visitas repetidas o en varias zonas y orientaciones."),
        }
        with Path(args.salida).open("x", encoding="utf-8") as file:
            json.dump(report, file, ensure_ascii=False, indent=2)
            file.write("\n")
        print(f"Lecturas alineadas: {len(alignments)}/{len(reads)}; zonas con puente propuesto: "
              f"{report['zonas_con_puente_propuesto']}/{len(zones)}; con coincidencia consistente: "
              f"{report['zonas_con_puente_consistente_origen']}/{len(zones)}")
        for name, result in policies.items():
            print(f"{name}: zonas consistentes en prefijo {result['zonas_por_prefijo']}: "
                  f"{result['media_zonas_consistentes_origen']:.2f} (media de {result['episodios']} episodios)")
        print(f"Informe: {args.salida}")
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
