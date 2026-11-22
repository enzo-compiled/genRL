"""Mide exhaustivamente el efecto del orden en casos evidence pequeños."""

import argparse
from collections import Counter
from itertools import permutations
import json
import math

from genrl.env.repeat_env import RepeatResolutionEnv
from genrl.graph.evidence_config import load_evidence_list


def analyze_case(case, gamma, max_zones=6):
    """Evalúa todos los órdenes válidos para un caso de hasta seis zonas."""
    zones = case.zones
    result = {
        "zonas": len(zones),
        "zonas_con_soporte_lecturas": sum(features[2] > 0 for _, features, _, _ in zones),
    }
    env = RepeatResolutionEnv(scenario="evidence", evidence_case=case)
    runs = []
    try:
        if len(zones) > max_zones:
            env.reset(options={"case_index": 0})
            statuses = Counter()
            terminated = False
            while not terminated:
                _, _, terminated, truncated, info = env.step(0)
                if truncated:
                    raise RuntimeError("El episodio se truncó durante el análisis")
                statuses[info["join_status"]] += 1
            result.update({"estado": "no_evaluado", "motivo": "supera el límite de zonas",
                           "estados_union": dict(statuses)})
            return result
        for order in permutations(name for name, _, _, _ in zones):
            env.reset(options={"case_index": 0})
            transitions = []
            for name in order:
                action = env.visible_zone_ids.index(name)
                _, reward, terminated, truncated, info = env.step(action)
                if truncated:
                    raise RuntimeError("El episodio se truncó durante el análisis")
                transitions.append({
                    "zona": name, "recompensa": reward,
                    "estado_union": info["join_status"], "motivo_union": info["join_reason"],
                    "delta_continuidad": info["continuity_delta"],
                })
            if not terminated:
                raise RuntimeError("El episodio no terminó tras procesar todas las zonas")
            rewards = [item["recompensa"] for item in transitions]
            runs.append({
                "orden": list(order),
                "suma": math.fsum(rewards),
                "retorno_descontado": math.fsum(gamma ** i * reward for i, reward in enumerate(rewards)),
                "transiciones": transitions,
            })
    finally:
        env.close()
    def summary(key):
        low = min(runs, key=lambda run: run[key])
        high = max(runs, key=lambda run: run[key])
        return {"minimo": low[key], "maximo": high[key], "diferencia": high[key] - low[key],
                "orden_minimo": low["orden"], "orden_maximo": high["orden"]}

    result.update({
        "estado": "evaluado",
        "ordenes_evaluados": len(runs),
        "estados_union": dict(Counter(item["estado_union"] for item in runs[0]["transiciones"])),
        "suma_sin_descuento": summary("suma"),
        "retorno_descontado": summary("retorno_descontado"),
        "ordenes": runs,
    })
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-list", required=True, help="Lista JSON de casos evidence")
    parser.add_argument("--gamma", type=float, default=0.99,
                        help="Factor de descuento para comparar retornos (por defecto 0.99)")
    parser.add_argument("--max-zonas", type=int, default=6,
                        help="Máximo de zonas para enumeración exhaustiva (1 a 6)")
    parser.add_argument("--resumen", action="store_true", help="Omitir el detalle de cada orden")
    args = parser.parse_args()
    if not math.isfinite(args.gamma) or not 0 <= args.gamma <= 1:
        parser.error("--gamma debe estar entre 0 y 1")
    if not 1 <= args.max_zonas <= 6:
        parser.error("--max-zonas debe estar entre 1 y 6")
    try:
        cases, _, paths = load_evidence_list(args.case_list)
        reports = []
        for case, path in zip(cases, paths):
            report = analyze_case(case, args.gamma, args.max_zonas)
            if args.resumen:
                report.pop("ordenes", None)
            reports.append({"case_config": str(path), **report})
        print(json.dumps({"gamma": args.gamma, "casos": reports}, ensure_ascii=False,
                         indent=2 if args.resumen else None))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
