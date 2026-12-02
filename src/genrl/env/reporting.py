"""Resumen del recorrido de zonas ya proporcionadas al entorno."""

import sys
from collections import Counter


def audit_zones(expected, visited, truncated):
    """Compara el recorrido con las zonas configuradas, sin inferir otras zonas."""
    expected = list(expected)
    visited = list(visited)
    counts = Counter(visited)
    expected_set = set(expected)
    missing = [zone for zone in expected if zone not in counts]
    duplicates = [zone for zone, count in counts.items() if count > 1]
    unexpected = [zone for zone in counts if zone not in expected_set]
    return {
        "zonas_proporcionadas": len(expected),
        "zonas_visitadas": len(expected_set.intersection(counts)),
        "orden": visited,
        "pendientes": missing,
        "duplicadas": duplicates,
        "inesperadas": unexpected,
        "truncado": bool(truncated),
        "recorrido_completo": not (missing or duplicates or unexpected or truncated),
    }


def print_zone_audit(audit, label):
    print(f"\n{label}", file=sys.stderr)
    print(
        f"Zonas proporcionadas: {audit['zonas_proporcionadas']}; "
        f"visitadas: {audit['zonas_visitadas']}; pendientes: {len(audit['pendientes'])}",
        file=sys.stderr,
    )
    print("Orden: " + (" -> ".join(audit["orden"]) or "(ninguna)"), file=sys.stderr)
    print("Pendientes: " + (", ".join(audit["pendientes"]) or "ninguna"), file=sys.stderr)
    if audit["duplicadas"]:
        print("Zonas repetidas: " + ", ".join(audit["duplicadas"]), file=sys.stderr)
    if audit["inesperadas"]:
        print("Zonas inesperadas: " + ", ".join(audit["inesperadas"]), file=sys.stderr)
    print(f"Recorrido completo: {'sí' if audit['recorrido_completo'] else 'no'}; "
          f"episodio truncado: {'sí' if audit['truncado'] else 'no'}", file=sys.stderr)
    print("Esto comprueba zonas configuradas, no detección de todas las zonas del grafo.",
          file=sys.stderr)
