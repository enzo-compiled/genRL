"""Resume auditorías de recorridos sintéticos por conjunto, sin modificar entradas."""

import argparse
from collections import Counter
import json
from pathlib import Path

from analizar_recorridos_sinteticos import analyze_files, budget_comparison, oracle_potential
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


def summarize_list(list_path, root, max_walks, detail=False, model_path=None, budget=None,
                   seed=0, random_repeats=20, device="cpu"):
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
        if model_path is not None:
            report["comparacion_presupuesto"] = {
                "presupuesto": budget,
                "politicas": budget_comparison(
                    case, report["zonas"], model_path, budget, seed, random_repeats, device),
            }
            summary["comparacion_presupuesto"] = report["comparacion_presupuesto"]
        for key, value in summary.items():
            if key == "comparacion_presupuesto":
                continue
            if key in grouped:
                grouped[key].update(value)
            else:
                totals[key] += value
        item = {"case_config": str(path), "caso": str(source), "conjunto": split, "resumen": summary}
        if detail:
            item["detalle"] = report
        elif "comparacion_presupuesto" in report:
            item["comparacion_presupuesto"] = report["comparacion_presupuesto"]
        reports.append(item)
    aggregate = {"casos": len(reports), **dict(totals),
                 **{key: dict(value) for key, value in grouped.items()}}
    if model_path is not None:
        names = ("dqn", "azar", "mayor_ambiguedad", "mayor_margen_lecturas",
                 "mayor_soporte_lecturas", "soporte_y_margen")
        policies = {}
        for name in names:
            scores = []
            counts = []
            for item in reports:
                details = item["comparacion_presupuesto"]["politicas"][name]["episodios_detalle"]
                denominator = min(budget, item["resumen"]["zonas"])
                case_scores = [run["zonas_con_potencial_oraculo"] / denominator
                               for run in details]
                scores.append(sum(case_scores) / len(case_scores))
                counts.append(sum(run["zonas_con_potencial_oraculo"] for run in details) / len(details))
            policies[name] = {
                "media_por_caso_fraccion_presupuesto_con_potencial": sum(scores) / len(scores),
                "media_por_caso_zonas_con_potencial": sum(counts) / len(counts),
                "casos": len(scores),
            }
        aggregate["comparacion_presupuesto"] = {
            "modelo": str(Path(model_path).resolve()), "presupuesto": budget,
            "repeticiones_azar_por_caso": random_repeats, "promedio_ponderado_igual_por_caso": True,
            "politicas": policies,
        }
    return {"case_list": str(Path(list_path).resolve()), "conjunto_origen": str(Path(root).resolve()),
            "casos": reports, "resumen": aggregate}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-list", required=True, help="Lista JSON de casos adaptados")
    parser.add_argument("--conjunto", required=True, help="Directorio original con manifest.json")
    parser.add_argument("--max-recorridos", type=int, default=5000)
    parser.add_argument("--detalle", action="store_true", help="Incluir auditoría completa por caso")
    parser.add_argument("--modelo", help="Checkpoint DQN para comparar orden por presupuesto")
    parser.add_argument("--presupuesto", type=int, help="Cantidad de zonas evaluadas al inicio")
    parser.add_argument("--repeticiones-azar", type=int, default=20)
    parser.add_argument("--semilla", type=int, default=0)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    if not 1 <= args.max_recorridos <= 10000:
        parser.error("--max-recorridos debe estar entre 1 y 10000")
    if (args.modelo is None) != (args.presupuesto is None):
        parser.error("--modelo y --presupuesto deben utilizarse juntos")
    if (args.presupuesto is not None and args.presupuesto < 1) or args.repeticiones_azar < 1 or args.semilla < 0:
        parser.error("presupuesto y repeticiones deben ser positivos; semilla no negativa")
    try:
        report = summarize_list(args.case_list, args.conjunto, args.max_recorridos, args.detalle,
                                args.modelo, args.presupuesto, args.semilla,
                                args.repeticiones_azar, args.device)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
