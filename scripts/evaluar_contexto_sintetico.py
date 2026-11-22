"""Audita enlaces candidatos con la referencia sintética, sin modificar recompensas."""

import argparse
from collections import Counter
import json

from genrl.graph.evidence_case import Candidate, _link_for
from genrl.graph.evidence_config import load_evidence_list
from genrl.reference.exact_context import exact_link_context
from genrl.reference.verifier import OrientedSegment, check_join


def evaluate_case(case, config):
    """Examina cada alternativa configurada y la escogida por la heurística."""
    selected = {name: candidate for name, _, _, candidate in case.zones}
    zones = []
    selected_counts = Counter()
    for zone in config["zones"]:
        candidates = []
        for item in zone["candidates"]:
            left = OrientedSegment(item["left"]["segment"], item["left"]["orientation"])
            right = OrientedSegment(item["right"]["segment"], item["right"]["orientation"])
            candidate = Candidate(left, right)
            context = exact_link_context(case, candidate)
            overlap = (int(_link_for(case.graph, candidate).overlap[:-1])
                       if case.join_overlap_mode == "exact" else None)
            conservative = check_join(left, right, placements=case.placements, reference=case.reference,
                                      max_gap=case.max_gap, max_overlap=case.max_overlap,
                                      expected_overlap=overlap)
            chosen = candidate == selected[zone["id"]]
            if chosen:
                selected_counts[context["estado"]] += 1
            candidates.append({"izquierda": [left.segment, left.orientation],
                               "derecha": [right.segment, right.orientation],
                               "seleccionado": chosen, "verificador_actual": conservative.status,
                               "motivo_verificador_actual": conservative.reason,
                               "contexto_exacto": context})
        zones.append({
            "zona": zone["id"],
            "alternativas_encontradas": sum(
                item["contexto_exacto"]["estado"] == "encontrado" for item in candidates),
            "candidatos": candidates,
        })
    return {"zonas": zones, "seleccionados_por_contexto": dict(selected_counts)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-list", required=True, help="Lista JSON de casos sintéticos")
    args = parser.parse_args()
    try:
        cases, _, paths = load_evidence_list(args.case_list)
        reports = []
        for case, path in zip(cases, paths):
            with path.open(encoding="utf-8") as handle:
                config = json.load(handle)
            reports.append({"case_config": str(path), **evaluate_case(case, config)})
        print(json.dumps({"metodo": "enlace_completo_exacto", "casos": reports},
                         ensure_ascii=False, indent=2))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
