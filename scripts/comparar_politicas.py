"""Compara el DQN con azar y reglas simples en los mismos casos."""

import argparse
from collections import Counter
import json

import numpy as np

from genrl.agent.masked_dqn import MaskedDQN
from genrl.env.repeat_env import RepeatResolutionEnv
from genrl.graph.evidence_config import load_evidence_config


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
    raise ValueError(f"Política desconocida: {policy}")


def episode(env, case_seed, policy, model, random_seed):
    observation, _ = env.reset(options={"case_seed": case_seed})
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
        else:
            item.update({"camino": history["path"], "correcta": info["correct"]})
        transitions.append(item)
    return {"recompensa_total": total, "truncado": bool(truncated), "transiciones": transitions}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model")
    parser.add_argument("--scenario", choices=("independent", "coupled", "evidence"), default="independent")
    parser.add_argument("--case-config", help="JSON de un caso evidence")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--seed", type=int, default=0, help="Semilla del azar")
    parser.add_argument("--random-repeats", type=int, default=20, help="Episodios aleatorios por caso")
    args = parser.parse_args()
    if (args.scenario == "evidence") != bool(args.case_config):
        parser.error("--case-config es obligatorio solo con --scenario evidence")
    if args.seed < 0 or args.random_repeats < 1:
        parser.error("--seed debe ser no negativa y --random-repeats positivo")
    try:
        case = load_evidence_config(args.case_config)[0] if args.case_config else None
    except (ValueError, OSError) as exc:
        parser.error(str(exc))

    seeds = tuple(range(500, 600)) if args.scenario == "independent" else (500,)
    env = RepeatResolutionEnv(seeds=seeds, scenario=args.scenario, evidence_case=case)
    try:
        model = MaskedDQN.load(args.model, env=env, device=args.device)
        policies = ("dqn", "azar", "mayor_ambiguedad", "mayor_margen_lecturas")
        results = {}
        for policy in policies:
            cases = []
            episodes = []
            for case_seed in seeds:
                repeats = args.random_repeats if policy == "azar" else 1
                runs = [episode(env, case_seed, policy, model,
                                np.random.SeedSequence([args.seed, case_seed, i]))
                        for i in range(repeats)]
                cases.append({"case_seed": case_seed, "episodios": runs})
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
                "casos": cases,
            }
        print(json.dumps({"scenario": args.scenario, "casos_distintos": len(seeds),
                          "semilla_azar": args.seed, "repeticiones_azar": args.random_repeats,
                          "politicas": results}, ensure_ascii=False))
    finally:
        env.close()


if __name__ == "__main__":
    main()
