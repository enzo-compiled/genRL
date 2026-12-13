"""Evalúa un DQN de ventanas frente a la regla y azar en las mismas muestras."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np
import torch

from evaluate_branch_ranking import episode
from genrl.agent.masked_dqn import MaskedDQN
from genrl.env.branch_ranking import BranchRankingEnv, branch_id
from genrl.env.branch_ranking_windows import load_window_cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entrenamiento", required=True)
    parser.add_argument("--grafos", nargs="+", required=True)
    parser.add_argument("--salida", required=True)
    parser.add_argument("--ventanas", type=int, default=3)
    parser.add_argument("--repeticiones-azar", type=int, default=3)
    parser.add_argument("--presupuesto", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    if min(args.ventanas, args.repeticiones_azar, args.presupuesto) < 1 or args.seed < 0:
        parser.error("ventanas, repeticiones y presupuesto deben ser positivos; seed no negativa")
    try:
        directory = Path(args.entrenamiento)
        with (directory / "entrenamiento.json").open(encoding="utf-8") as file:
            training = json.load(file)
        if training["escenario"] != "branch_ranking_ventanas_v1":
            raise ValueError("El modelo no corresponde a branch_ranking_ventanas_v1")
        cases = load_window_cases(args.grafos)
        capacity = training["capacidad"]
        torch.set_num_threads(1)
        results = []
        model = None
        for case in cases:
            rng = np.random.default_rng(args.seed)
            sampled = set()
            windows = []
            for window_number in range(args.ventanas):
                selected = rng.choice(len(case["branches"]), size=min(capacity, len(case["branches"])),
                                      replace=False)
                sampled.update(int(i) for i in selected)
                branches = [case["branches"][int(i)] for i in selected]
                env = BranchRankingEnv([{"path": case["path"], "branches": branches, "unscored": []}],
                                       capacity)
                try:
                    if model is None:
                        model = MaskedDQN.load(directory / "modelo.zip", env=env, device=args.device)
                    policies = {}
                    for policy in ("dqn", "producto", "azar"):
                        repeats = args.repeticiones_azar if policy == "azar" else 1
                        runs = [episode(env, 0, policy, model, args.seed + window_number * repeats + i,
                                        args.presupuesto) for i in range(repeats)]
                        inversions = [r["fraccion_inversiones"] for r in runs
                                      if r["fraccion_inversiones"] is not None]
                        policies[policy] = {
                            "producto_medio_prefijo": float(np.mean([r["producto_medio_prefijo"] for r in runs])),
                            "fraccion_inversiones_media": float(np.mean(inversions)) if inversions else None,
                            "episodios": runs,
                        }
                    windows.append({"candidatas": [branch_id(b) for b in branches], "politicas": policies})
                finally:
                    env.close()
            results.append({
                "grafo": case["path"], "puntuables": len(case["branches"]),
                "sin_puntuacion": len(case["unscored"]),
                "candidatas_distintas_muestreadas": len(sampled),
                "fraccion_puntuables_muestreada": len(sampled) / len(case["branches"]),
                "ventanas": windows,
            })
            print(f"{case['path']}: {len(case['branches'])} puntuables; "
                  f"{len(sampled)} candidatas distintas en {len(windows)} ventanas", file=sys.stderr)
        report = {
            "modelo": str(directory / "modelo.zip"), "seed": args.seed,
            "repeticiones_azar": args.repeticiones_azar,
            "advertencia": "Comparación por ventanas de una regla topológica; no es un ranking "
                           "completo del grafo ni mide resolución biológica.",
            "casos": results,
        }
        with Path(args.salida).open("x", encoding="utf-8") as file:
            json.dump(report, file, ensure_ascii=False, indent=2)
            file.write("\n")
        print(f"Informe: {args.salida}", file=sys.stderr)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
