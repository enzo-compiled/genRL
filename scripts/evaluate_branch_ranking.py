"""Compara el orden del DQN con azar y la regla de producto."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np
import torch

from genrl.agent.masked_dqn import MaskedDQN
from genrl.env.branch_ranking import BranchRankingEnv, branch_id, branch_product, load_ranking_cases


def metrics(history, budget):
    products = [item["producto"] for item in history]
    inversions = sum(a > b for index, a in enumerate(products) for b in products[index + 1:])
    comparable = sum(a != b for index, a in enumerate(products) for b in products[index + 1:])
    return {
        "presupuesto": min(budget, len(products)),
        "producto_medio_prefijo": float(np.mean(products[:budget])),
        "inversiones": inversions,
        "pares_comparables": comparable,
        "fraccion_inversiones": inversions / comparable if comparable else None,
    }


def episode(env, case_index, policy, model, seed, budget):
    observation, _ = env.reset(seed=seed, options={"case_index": case_index})
    expected = [branch_id(branch) for branch in env.remaining]
    rng = np.random.default_rng(seed)
    terminated = False
    while not terminated:
        if policy == "dqn":
            action, _ = model.predict(observation, deterministic=True)
            action = int(action)
        elif policy == "producto":
            action = min(range(len(env.remaining)), key=lambda i: branch_product(env.remaining[i]))
        elif policy == "azar":
            action = int(rng.integers(len(env.remaining)))
        else:
            raise ValueError(f"Política desconocida: {policy}")
        observation, _, terminated, truncated, info = env.step(action)
        if info["invalid"]:
            raise RuntimeError("La política seleccionó una acción enmascarada")
        if truncated:
            raise RuntimeError("Episodio truncado")
    history = list(env.history)
    visited = [item["zona"] for item in history]
    if len(visited) != len(expected) or len(set(visited)) != len(visited) or set(visited) != set(expected):
        raise RuntimeError("Recorrido incompleto o con duplicados")
    return {"recorrido_completo": True, "orden": history, **metrics(history, budget)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entrenamiento", required=True, help="Directorio del entrenamiento branch_ranking_v1")
    parser.add_argument("--grafos", nargs="+", required=True, help="GFA de evaluación")
    parser.add_argument("--salida", required=True, help="Archivo JSON nuevo")
    parser.add_argument("--presupuesto", type=int, default=20)
    parser.add_argument("--repeticiones-azar", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    if args.presupuesto < 1 or args.repeticiones_azar < 1 or args.seed < 0:
        parser.error("presupuesto y repeticiones deben ser positivos y seed no negativa")
    try:
        directory = Path(args.entrenamiento)
        with (directory / "entrenamiento.json").open(encoding="utf-8") as file:
            training = json.load(file)
        if training["escenario"] != "branch_ranking_v1":
            raise ValueError("El modelo no corresponde a branch_ranking_v1")
        cases = load_ranking_cases(args.grafos)
        env = BranchRankingEnv(cases, training["capacidad"])
        torch.set_num_threads(1)
        try:
            model = MaskedDQN.load(directory / "modelo.zip", env=env, device=args.device)
            results = []
            for index, case in enumerate(cases):
                record = {
                    "grafo": case["path"],
                    "puntuables": len(case["branches"]),
                    "sin_puntuacion": [branch_id(branch) for branch in case["unscored"]],
                    "politicas": {},
                }
                for policy in ("dqn", "producto", "azar"):
                    repeats = args.repeticiones_azar if policy == "azar" else 1
                    runs = [episode(env, index, policy, model, args.seed + i, args.presupuesto)
                            for i in range(repeats)]
                    valid_inversions = [r["fraccion_inversiones"] for r in runs
                                        if r["fraccion_inversiones"] is not None]
                    record["politicas"][policy] = {
                        "producto_medio_prefijo": float(np.mean([r["producto_medio_prefijo"] for r in runs])),
                        "fraccion_inversiones_media": float(np.mean(valid_inversions)) if valid_inversions else None,
                        "episodios": runs,
                    }
                results.append(record)
                print(f"{case['path']}: {len(case['branches'])} candidatas puntuables; "
                      + "; ".join(f"{p} producto medio prefijo="
                                  f"{record['politicas'][p]['producto_medio_prefijo']:.3f}"
                                  for p in ("dqn", "producto", "azar")), file=sys.stderr)
        finally:
            env.close()
        report = {"modelo": str(directory / "modelo.zip"), "seed": args.seed,
                  "repeticiones_azar": args.repeticiones_azar,
                  "advertencia": "Evaluación frente a la misma regla topológica usada para entrenar; "
                                 "no mide resolución ni validez biológica.",
                  "casos": results}
        with Path(args.salida).open("x", encoding="utf-8") as file:
            json.dump(report, file, ensure_ascii=False, indent=2)
            file.write("\n")
        print(f"Informe de evaluación: {args.salida}", file=sys.stderr)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
