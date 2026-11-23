"""Audita recorridos entrada-zona-salida con verdad sintética, fuera del DQN."""

import argparse
from collections import Counter
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys

from genrl.graph.evidence_config import load_evidence_config
from genrl.reference.synthetic_walks import audit_synthetic_gaf, inspect_walk, load_synthetic_truth


def analyze(case, truth, genome, intervals, max_walks):
    results = []
    total = 0
    for zone_id, _, _, selected in case.zones:
        if selected.left.orientation != "+" or selected.right.orientation != "+":
            raise ValueError(f"{zone_id}: solo se admiten candidatos +/+")
        center = selected.left.segment
        incident = [link for link in case.graph.links
                    if link.target == center or link.source == center]
        if any(link.source_orientation != "+" or link.target_orientation != "+" for link in incident):
            raise ValueError(f"{zone_id}: enlaces orientados no admitidos en este diagnóstico")
        incoming = [link for link in incident if link.target == center]
        outgoing = [link for link in incident if link.source == center]
        pairs = [(a.source, center, b.target) for a in incoming for b in outgoing]
        if len(set(pairs)) != len(pairs):
            raise ValueError(f"{zone_id}: enlaces duplicados")
        total += len(pairs)
        if total > max_walks:
            raise ValueError(f"Se supera --max-recorridos ({max_walks})")
        walks = []
        for path in pairs:
            if len(set(path)) < 3:
                context = {"estado": "no_evaluable", "motivo": "ciclo o segmento repetido"}
            else:
                context = inspect_walk(case, path, genome, truth, intervals)
            walks.append({"segmentos": list(path),
                          "salida_seleccionada": path[2] == selected.right.segment,
                          **context})
        results.append({"zona": zone_id, "segmento_central": center,
                        "entradas": len(incoming), "salidas": len(outgoing),
                        "recorridos": walks})
    return results


def oracle_potential(zone):
    return any(
        walk["salida_seleccionada"] and walk.get("ocurrencias_orientadas") == 1
        and any(read["mapeo_exacto_unico_en_referencia"]
                for read in walk["ocurrencias"][0]["lecturas_que_cruzan_ambos_flancos"])
        for walk in zone["recorridos"]
    )


def budget_comparison(case, zones, model_path, budget, seed, repeats, device):
    """Compara prefijos; la verdad no interviene en la selección de acciones."""
    import numpy as np

    from comparar_politicas import episode
    from genrl.agent.masked_dqn import MaskedDQN
    from genrl.env.repeat_env import RepeatResolutionEnv

    labels = {zone["zona"]: oracle_potential(zone) for zone in zones}
    env = RepeatResolutionEnv(scenario="evidence", evidence_case=case)
    try:
        with redirect_stdout(sys.stderr):
            model = MaskedDQN.load(model_path, env=env, device=device)
        policies = {}
        for policy in ("dqn", "azar", "mayor_ambiguedad", "mayor_margen_lecturas",
                       "mayor_soporte_lecturas", "soporte_y_margen"):
            runs = []
            for index in range(repeats if policy == "azar" else 1):
                result = episode(env, 0, policy, model, np.random.SeedSequence([seed, index]))
                prefix = result["transiciones"][:budget]
                runs.append({
                    "zonas": [item["zona"] for item in prefix],
                    "zonas_con_potencial_oraculo": sum(labels[item["zona"]] for item in prefix),
                })
            policies[policy] = {"episodios": len(runs),
                                "media_zonas_con_potencial_oraculo": sum(
                                    item["zonas_con_potencial_oraculo"] for item in runs) / len(runs),
                                "episodios_detalle": runs}
        return policies
    finally:
        env.close()


def analyze_files(config_path, source, max_walks, case=None):
    """Analiza un caso, verificando que sus archivos provengan del generador."""
    config_path = Path(config_path).resolve()
    source = Path(source).resolve()
    if case is None:
        case, _ = load_evidence_config(config_path)
    with config_path.open(encoding="utf-8") as handle:
        config = json.load(handle)
    for zone in config["zones"]:
        if any(candidate["left"] != {"segment": zone["repeat_segment"], "orientation": "+"}
               or candidate["right"]["orientation"] != "+" for candidate in zone["candidates"]):
            raise ValueError(f"{zone['id']}: se requieren candidatos salientes +/+ de la zona")
    for key, name in (("gfa", "grafo.gfa"), ("reference", "genoma.fa")):
        if not (config_path.parent / config[key]).samefile(source / name):
            raise ValueError(f"El {key} del caso no corresponde a {source / name}")
    if any(set(sequence) - set("ACGT") for sequence in case.reference.values()):
        raise ValueError("La referencia sintética debe contener solo ACGT")
    ref_name, genome, truth, intervals = load_synthetic_truth(source, case.reference)
    gaf = audit_synthetic_gaf(config_path.parent / config["gaf"], case, genome, truth)
    report = {"case_config": str(config_path), "caso": str(source), "referencia": ref_name,
              "metodo": "entrada_zona_salida_exacto", "zonas": analyze(
                  case, truth, genome, intervals, max_walks),
              "auditoria_gaf": {"resumen": dict(Counter(x["estado"] for x in gaf)),
                                "alineamientos": gaf}}
    return report, case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-config", required=True, help="case.json del adaptador sintético")
    parser.add_argument("--caso", required=True, help="Caso original con FASTA y archivos de verdad")
    parser.add_argument("--max-recorridos", type=int, default=5000)
    parser.add_argument("--modelo", help="Checkpoint para comparar políticas por presupuesto")
    parser.add_argument("--presupuesto", type=int, help="Número máximo de zonas en el prefijo")
    parser.add_argument("--repeticiones-azar", type=int, default=20)
    parser.add_argument("--semilla", type=int, default=0)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    if not 1 <= args.max_recorridos <= 10000:
        parser.error("--max-recorridos debe estar entre 1 y 10000")
    if (args.modelo is None) != (args.presupuesto is None):
        parser.error("--modelo y --presupuesto deben utilizarse juntos")
    if ((args.presupuesto is not None and args.presupuesto < 1)
            or args.repeticiones_azar < 1 or args.semilla < 0):
        parser.error("presupuesto y repeticiones deben ser positivos; semilla no negativa")
    try:
        report, case = analyze_files(args.case_config, args.caso, args.max_recorridos)
        if args.modelo:
            report["comparacion_presupuesto"] = {
                "presupuesto": args.presupuesto,
                "regla": ("salida seleccionada con un recorrido de tres segmentos de ocurrencia "
                          "orientada única y lectura exacta única que cruza ambos flancos"),
                "politicas": budget_comparison(case, report["zonas"], args.modelo,
                                                args.presupuesto, args.semilla,
                                                args.repeticiones_azar, args.device),
            }
        print(json.dumps(report, ensure_ascii=False, indent=2))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
