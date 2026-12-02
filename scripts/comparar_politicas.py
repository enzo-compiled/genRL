"""Compara el DQN con azar y reglas simples en los mismos casos."""

import argparse
from collections import Counter
import json
import sys

import numpy as np

from genrl.agent.masked_dqn import MaskedDQN
from genrl.env.reporting import audit_zones, print_zone_audit
from genrl.env.repeat_env import RepeatResolutionEnv
from genrl.graph.evidence_config import load_evidence_config, load_evidence_list
from genrl.reference.exact_context import exact_link_context


def select_action(policy, observation, model, rng):
    valid = np.flatnonzero(observation[:, 0] > 0)
    if not len(valid):
        raise ValueError("No hay acciones válidas")
    if policy == "dqn":
        action, _ = model.predict(observation, deterministic=True)
        return int(action)
    if policy == "azar":
        return int(rng.choice(valid))
    if policy == "mayor_ambiguedad":
        return int(valid[0])
    if policy == "mayor_margen_lecturas":
        return int(valid[np.argmax(observation[valid, 4])])
    if policy == "mayor_soporte_lecturas":
        return int(valid[np.argmax(observation[valid, 3])])
    if policy == "soporte_y_margen":
        return int(max(valid, key=lambda i: (observation[i, 3], observation[i, 4], -i)))
    raise ValueError(f"Política desconocida: {policy}")


def episode(env, case_seed, policy, model, random_seed, case_index=None, contexts=None):
    options = {"case_seed": case_seed}
    if case_index is not None:
        options["case_index"] = case_index
    observation, _ = env.reset(options=options)
    rng = np.random.default_rng(random_seed)
    total = 0.0
    transitions = []
    terminated = truncated = False
    while not (terminated or truncated):
        action = select_action(policy, observation, model, rng)
        if not env.get_action_mask()[action]:
            raise RuntimeError(f"{policy}: acción no válida")
        observation, reward, terminated, truncated, info = env.step(action)
        if info["invalid"]:
            raise RuntimeError(f"{policy}: transición inválida")
        total += reward
        history = env.history[-1]
        item = {"zona": history["zone"], "recompensa": reward}
        if env.scenario == "evidence":
            candidate = history["candidate"]
            item.update({
                "enlace": {"izquierda": [candidate.left.segment, candidate.left.orientation],
                           "derecha": [candidate.right.segment, candidate.right.orientation]},
                "estado_union": info["join_status"],
                "motivo_union": info["join_reason"],
                "n50_antes": info["continuity_before"].n50,
                "n50_despues": info["continuity_after"].n50,
                "continuidad_estado": info["continuity_after"].status,
                "continuidad_motivo": info["continuity_after"].reason,
                "delta_continuidad": info["continuity_delta"],
            })
            if contexts is not None:
                item["contexto_exacto"] = contexts[history["zone"]]
        else:
            item.update({"camino": history["path"], "correcta": info["correct"]})
        transitions.append(item)
    return {"recompensa_total": total, "truncado": bool(truncated), "transiciones": transitions}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model")
    parser.add_argument("--scenario", choices=("independent", "coupled", "evidence"), default="independent")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--case-config", help="JSON de un caso evidence")
    group.add_argument("--case-list", help="JSON con rutas de casos evidence")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--seed", type=int, default=0, help="Semilla del azar")
    parser.add_argument("--random-repeats", type=int, default=20, help="Episodios aleatorios por caso")
    parser.add_argument("--contexto-exacto", action="store_true",
                        help="Añadir diagnóstico contra referencia sintética sin modificar recompensas")
    args = parser.parse_args()
    if (args.scenario == "evidence") != bool(args.case_config or args.case_list):
        parser.error("--case-config o --case-list es obligatorio solo con --scenario evidence")
    if args.seed < 0 or args.random_repeats < 1:
        parser.error("--seed debe ser no negativa y --random-repeats positivo")
    if args.contexto_exacto and args.scenario != "evidence":
        parser.error("--contexto-exacto solo se admite con --scenario evidence")
    try:
        case = load_evidence_config(args.case_config)[0] if args.case_config else None
        cases, _, paths = load_evidence_list(args.case_list) if args.case_list else (None, None, None)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))

    seeds = tuple(range(500, 600)) if args.scenario == "independent" else (
        tuple(range(len(cases))) if cases else (500,))
    case_contexts = {}
    if args.contexto_exacto:
        for case_seed in seeds:
            evidence = cases[case_seed] if cases else case
            case_contexts[case_seed] = {
                name: exact_link_context(evidence, candidate)
                for name, _, _, candidate in evidence.zones
            }
    env = RepeatResolutionEnv(seeds=seeds, scenario=args.scenario, evidence_case=case, evidence_cases=cases)
    try:
        model = MaskedDQN.load(args.model, env=env, device=args.device)
        policies = ("dqn", "azar", "mayor_ambiguedad", "mayor_margen_lecturas",
                    "mayor_soporte_lecturas", "soporte_y_margen")
        results = {}
        for policy in policies:
            cases_report = []
            episodes = []
            for case_seed in seeds:
                repeats = args.random_repeats if policy == "azar" else 1
                runs = [episode(env, case_seed, policy, model,
                                np.random.SeedSequence([args.seed, case_seed, i]),
                                case_index=case_seed if cases else None,
                                contexts=case_contexts.get(case_seed))
                        for i in range(repeats)]
                record = {"case_seed": case_seed, "episodios": runs}
                if paths:
                    record["case_config"] = str(paths[case_seed])
                if args.scenario == "evidence":
                    evidence = cases[case_seed] if cases else case
                    record["calidad_evidencia"] = {
                        "zonas": len(evidence.zones),
                        "zonas_con_soporte_lecturas": sum(
                            features[2] > 0 for _, features, _, _ in evidence.zones
                        ),
                    }
                cases_report.append(record)
                episodes.extend(runs)
            counts = Counter()
            first = Counter()
            for run in episodes:
                for transition in run["transiciones"]:
                    label = transition.get("estado_union")
                    if label is None:
                        label = "correcta" if transition["correcta"] else "incorrecta"
                    counts[label] += 1
                transition = run["transiciones"][0]
                label = transition.get("estado_union")
                if label is None:
                    label = "correcta" if transition["correcta"] else "incorrecta"
                first[label] += 1
            results[policy] = {
                "episodios": len(episodes),
                "recompensa_media": float(np.mean([run["recompensa_total"] for run in episodes])),
                "resultados": dict(counts), "primeras_decisiones": dict(first),
                "casos": cases_report,
            }
        if args.scenario == "evidence":
            print("\nResumen de comparación (recompensa media sin descuento)", file=sys.stderr)
            for policy, result in results.items():
                print(f"{policy}: episodios={result['episodios']}, "
                      f"recompensa_media={result['recompensa_media']:.3f}, "
                      f"estados={result['resultados']}", file=sys.stderr)
            for index, record in enumerate(results["dqn"]["casos"]):
                evidence = cases[index] if cases else case
                run = record["episodios"][0]
                audit = audit_zones(
                    [name for name, _, _, _ in evidence.zones],
                    [transition["zona"] for transition in run["transiciones"]],
                    run["truncado"],
                )
                label = record.get("case_config", args.case_config)
                print_zone_audit(audit, f"Recorrido DQN: {label}")
        print(json.dumps({"scenario": args.scenario, "casos_distintos": len(seeds),
                          "semilla_azar": args.seed, "repeticiones_azar": args.random_repeats,
                          "politicas": results}, ensure_ascii=False))
    finally:
        env.close()


if __name__ == "__main__":
    main()
