"""Resume auditorías de recorridos sintéticos por conjunto, sin modificar entradas."""

import argparse
from collections import Counter
import json
from pathlib import Path

from analizar_recorridos_sinteticos import analyze_files, oracle_potential
from genrl.graph.evidence_config import load_evidence_list


def summarize(report):
    zones = report["zonas"]
    walks = [walk for zone in zones for walk in zone["recorridos"]]
    occurrences = [occurrence for walk in walks for occurrence in walk.get("ocurrencias", [])]
    selected_walks = [[walk for walk in zone["recorridos"] if walk["salida_seleccionada"]]
                      for zone in zones]
    return {
        "zonas": len(zones),
        "zonas_sin_entrada": sum(zone["entradas"] == 0 for zone in zones),
        "zonas_con_potencial_oraculo": sum(oracle_potential(zone) for zone in zones),
        "zonas_con_salida_no_evaluable_o_sin_entrada": sum(
            not selected or any(walk["estado"] == "no_evaluable" for walk in selected)
            for selected in selected_walks),
        "recorridos": len(walks),
        "estados_recorridos": dict(Counter(walk["estado"] for walk in walks)),
        "motivos_no_evaluables": dict(Counter(walk["motivo"] for walk in walks
                                             if walk["estado"] == "no_evaluable")),
        "ocurrencias_orientadas": len(occurrences),
        "ocurrencias_con_lectura_puente": sum(
            bool(occurrence["lecturas_que_cruzan_ambos_flancos"]) for occurrence in occurrences),
        "ocurrencias_con_lectura_puente_exacta_unica": sum(
            any(read["mapeo_exacto_unico_en_referencia"] is True
                for read in occurrence["lecturas_que_cruzan_ambos_flancos"])
            for occurrence in occurrences),
        "gaf": report["auditoria_gaf"]["resumen"],
    }


def source_index(root):
    """Relaciona GFA del manifiesto con sus casos, sin depender del orden."""
    root = Path(root).resolve()
    with (root / "manifest.json").open(encoding="utf-8") as handle:
        manifest = json.load(handle)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("casos"), list) or not manifest["casos"]:
        raise ValueError("El manifiesto debe contener una lista no vacía de casos")
    index = {}
    seen_sources = set()
    for record in manifest["casos"]:
        if (not isinstance(record, dict) or record.get("conjunto") not in ("train", "validacion", "prueba")
                or not isinstance(record.get("directorio"), str) or not record["directorio"]):
            raise ValueError("Registro inválido en el manifiesto")
        source = (root / record["directorio"]).resolve()
        if root not in source.parents or source in seen_sources:
            raise ValueError(f"Directorio duplicado o fuera del conjunto: {source}")
        seen_sources.add(source)
        graph = (source / "grafo.gfa").resolve()
        if graph in index:
            raise ValueError(f"GFA duplicado en el manifiesto: {graph}")
        index[graph] = (source, record["conjunto"])
    return index


def summarize_list(list_path, root, max_walks, detail=False):
    cases, _, paths = load_evidence_list(list_path)
    index = source_index(root)
    reports = []
    seen = set()
    totals = Counter()
    grouped = {key: Counter() for key in ("estados_recorridos", "motivos_no_evaluables", "gaf")}
    for case, path in zip(cases, paths):
        with path.open(encoding="utf-8") as handle:
            config = json.load(handle)
        graph = (path.parent / config["gfa"]).resolve()
        if graph not in index:
            raise ValueError(f"{path}: GFA no corresponde a ningún caso del manifiesto: {graph}")
        source, split = index[graph]
        if source in seen:
            raise ValueError(f"El caso aparece más de una vez en la lista: {source}")
        seen.add(source)
        try:
            report, _ = analyze_files(path, source, max_walks, case)
        except (ValueError, OSError) as exc:
            raise ValueError(f"{path} ({source}): {exc}") from exc
        summary = summarize(report)
        for key, value in summary.items():
            if key in grouped:
                grouped[key].update(value)
            else:
                totals[key] += value
        item = {"case_config": str(path), "caso": str(source), "conjunto": split, "resumen": summary}
        if detail:
            item["detalle"] = report
        reports.append(item)
    return {"case_list": str(Path(list_path).resolve()), "conjunto_origen": str(Path(root).resolve()),
            "casos": reports, "resumen": {"casos": len(reports), **dict(totals),
                                           **{key: dict(value) for key, value in grouped.items()}}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-list", required=True, help="Lista JSON de casos adaptados")
    parser.add_argument("--conjunto", required=True, help="Directorio original con manifest.json")
    parser.add_argument("--max-recorridos", type=int, default=5000)
    parser.add_argument("--detalle", action="store_true", help="Incluir auditoría completa por caso")
    args = parser.parse_args()
    if not 1 <= args.max_recorridos <= 10000:
        parser.error("--max-recorridos debe estar entre 1 y 10000")
    try:
        report = summarize_list(args.case_list, args.conjunto, args.max_recorridos, args.detalle)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
