"""Evaluacion de un agente en GraphEnv frente a una politica aleatoria."""

import argparse

import numpy as np
from stable_baselines3 import DQN

from genrl.prototypes.envs.branch_env import SPLITS, BranchEnv
from genrl.prototypes.envs.graph_env import GraphEnv
from genrl.prototypes.evaluation.hic import evaluate_hic


def run_episodes(env, policy, episodes, seed):
    """Ejecuta episodios y cuenta como terminan: meta, callejon o truncado."""
    counts = {"goal": 0, "dead_end": 0, "truncated": 0}
    total_reward = 0.0
    for i in range(episodes):
        obs, _ = env.reset(seed=seed + i)
        done = False
        while not done:
            obs, reward, terminated, truncated, info = env.step(policy(obs))
            total_reward += reward
            done = terminated or truncated
        if truncated:
            counts["truncated"] += 1
        elif info["reached_goal"] if "reached_goal" in info else obs == GraphEnv._GOAL:
            counts["goal"] += 1
        else:
            counts["dead_end"] += 1
    counts["mean_reward"] = total_reward / episodes
    return counts


def evaluate_branch(model_path, split="test", episodes=500, seed=5000):
    """Compara DQN, azar y un oraculo de maximo soporte en grafos de un conjunto.

    El oraculo elige la rama existente con mayor soporte observado: es una
    referencia heuristica, no un limite teorico de lo que se puede lograr.
    """
    env = BranchEnv(graph_seeds=SPLITS[split])
    env.action_space.seed(seed)
    model = DQN.load(model_path)

    def agent(obs):
        return int(model.predict(obs, deterministic=True)[0])

    def oracle(obs):
        scores = [obs[2 * i + 1] if obs[2 * i] else -1.0 for i in range(env.max_branches)]
        return int(np.argmax(scores))

    def random_policy(obs):
        return int(env.action_space.sample())

    return {
        "dqn": run_episodes(env, agent, episodes, seed),
        "oracle": run_episodes(env, oracle, episodes, seed),
        "random": run_episodes(env, random_policy, episodes, seed),
    }


def evaluate(model_path, episodes=100, seed=1000):
    env = GraphEnv()
    model = DQN.load(model_path)

    def agent(obs):
        return int(model.predict(obs, deterministic=True)[0])

    env.action_space.seed(seed)

    def random_policy(obs):
        return int(env.action_space.sample())

    return {
        "dqn": run_episodes(env, agent, episodes, seed),
        "random": run_episodes(env, random_policy, episodes, seed),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model_path")
    parser.add_argument("--episodes", type=int, default=None, help="Numero de episodios para graph o branch")
    parser.add_argument("--env", choices=("graph", "branch", "hic"), default="graph")
    parser.add_argument("--split", choices=tuple(SPLITS), default="test")
    args = parser.parse_args()
    if args.env == "hic":
        if args.episodes is not None:
            parser.error("--episodes no se usa con hic; se evalua cada caso del conjunto una vez")
        results = evaluate_hic(args.model_path, args.split)
    elif args.env == "branch":
        results = evaluate_branch(args.model_path, args.split, args.episodes if args.episodes is not None else 100)
    else:
        results = evaluate(args.model_path, args.episodes if args.episodes is not None else 100)
    for name, result in results.items():
        print(name, result)


if __name__ == "__main__":
    main()
