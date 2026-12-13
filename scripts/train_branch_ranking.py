"""Entrena desde cero un DQN de priorización topológica."""

import argparse
import json
from pathlib import Path
import sys
import time

import torch

from genrl.agent.masked_dqn import MaskedDQN, RowPolicy
from genrl.env.branch_ranking import BranchRankingEnv, load_ranking_cases
from genrl.env.branch_ranking_windows import BranchRankingWindowsEnv, load_window_cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grafos", nargs="+", required=True, help="GFA de entrenamiento")
    parser.add_argument("--salida", required=True, help="Directorio nuevo para modelo e informe")
    parser.add_argument("--timesteps", type=int, default=5000)
    parser.add_argument("--capacidad", type=int, default=512)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--ventanas", action="store_true",
                        help="Muestrea hasta capacidad candidatas por episodio, sin ordenar el grafo completo")
    args = parser.parse_args()
    if args.timesteps <= 0 or args.capacidad <= 0 or args.seed < 0:
        parser.error("timesteps y capacidad deben ser positivos y seed no negativa")
    try:
        cases = load_window_cases(args.grafos) if args.ventanas else load_ranking_cases(args.grafos)
        env = (BranchRankingWindowsEnv(cases, args.capacidad) if args.ventanas
               else BranchRankingEnv(cases, args.capacidad))
        output = Path(args.salida)
        output.mkdir(parents=True, exist_ok=False)
        torch.set_num_threads(1)
        model = MaskedDQN(RowPolicy, env, learning_starts=100, buffer_size=1000,
                          batch_size=32, train_freq=4, gradient_steps=1,
                          target_update_interval=250, seed=args.seed, device=args.device,
                          verbose=0)
        start = time.perf_counter()
        try:
            model.learn(args.timesteps)
            model.save(output / "modelo.zip")
            summary = {
                "objetivo": "priorizar menor producto de entradas y salidas",
                "recompensa": "2 / (entradas * salidas)",
                "escenario": "branch_ranking_ventanas_v1" if args.ventanas else "branch_ranking_v1",
                "timesteps_solicitados": args.timesteps,
                "timesteps_ejecutados": model.num_timesteps,
                "seed": args.seed, "capacidad": args.capacidad, "device": str(model.device),
                "duracion_segundos": round(time.perf_counter() - start, 3),
                "modelo": "modelo.zip",
                "grafos": [{"ruta": case["path"], "puntuables": len(case["branches"]),
                            "sin_puntuacion": len(case["unscored"])} for case in cases],
                "aviso": "El entrenamiento no es una evaluación; se imita una regla topológica.",
            }
            if args.ventanas:
                for index, graph in enumerate(summary["grafos"]):
                    graph["ventanas_iniciadas"] = env.episodes_by_case[index]
                    graph["candidatas_distintas_muestreadas"] = len(env.sampled_by_case[index])
                summary["aviso"] = ("Cada episodio ordena una muestra sin reemplazo; "
                                    "no se obtiene un ranking completo del grafo.")
            with (output / "entrenamiento.json").open("x", encoding="utf-8") as file:
                json.dump(summary, file, ensure_ascii=False, indent=2)
                file.write("\n")
        finally:
            env.close()
        print(f"Entrenamiento: {model.num_timesteps} pasos; {len(cases)} grafos; "
              f"modelo: {output / 'modelo.zip'}; informe: {output / 'entrenamiento.json'}")
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
