"""Entrenamiento de un DQN en GraphEnv; el modelo se guarda en disco."""

import argparse
from pathlib import Path

from stable_baselines3 import DQN

from genrl.prototypes.envs.branch_env import SPLITS, BranchEnv
from genrl.prototypes.envs.graph_env import GraphEnv
from genrl.prototypes.envs.hic_env import HiCBranchEnv


def make_env(name):
    """Crea el entorno por nombre; `branch` usa solo los grafos de entrenamiento."""
    if name == "graph":
        return GraphEnv()
    if name == "branch":
        return BranchEnv(graph_seeds=SPLITS["train"])
    if name == "hic":
        return HiCBranchEnv()
    raise ValueError(f"entorno desconocido: {name!r}")


def train(output, timesteps=5000, seed=0, env_name="graph"):
    env = make_env(env_name)
    model = DQN(
        "MlpPolicy",
        env,
        learning_starts=100,
        target_update_interval=250,
        exploration_fraction=0.3,
        seed=seed,
        verbose=0,
    )
    model.learn(total_timesteps=timesteps)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    model.save(output)
    return model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=None)
    parser.add_argument("--timesteps", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--env", choices=("graph", "branch", "hic"), default="graph")
    args = parser.parse_args()
    output = args.output if args.output is not None else f"outputs/dqn_{args.env}"
    train(output, args.timesteps, args.seed, args.env)
    print(f"Modelo guardado en {output if output.endswith('.zip') else output + '.zip'}")


if __name__ == "__main__":
    main()
