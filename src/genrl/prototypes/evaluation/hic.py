"""Comparacion de DQN y referencias en los mismos casos sinteticos."""

import numpy as np
from stable_baselines3 import DQN

from genrl.prototypes.envs.hic_env import FEATURES_PER_BRANCH, SPLITS, HiCBranchEnv


def random_policy(obs, rng):
    candidates = np.flatnonzero(obs[::FEATURES_PER_BRANCH])
    return int(rng.choice(candidates))


def evidence_policy(obs):
    """Media de soportes disponibles; no utiliza la verdad oculta."""
    candidates = obs.reshape(-1, FEATURES_PER_BRANCH)
    scores = []
    for exists, graph, hic_available, hic in candidates:
        if not exists:
            scores.append(-1.0)
        elif hic_available:
            scores.append((graph + hic) / 2)
        else:
            scores.append(graph)
    return int(np.argmax(scores))


def evaluate_hic(model_path, split="test", seed=0):
    env = HiCBranchEnv(case_seeds=SPLITS[split])
    model = DQN.load(model_path)
    rng = np.random.default_rng(seed)
    policies = {
        "dqn": lambda obs: int(model.predict(obs, deterministic=True)[0]),
        "evidence": evidence_policy,
        "random": lambda obs: random_policy(obs, rng),
        "abstain": lambda obs: env.abstain_action,
    }
    results = {}
    for name, policy in policies.items():
        counts = {"valid": 0, "invalid_choice": 0, "invalid": 0, "abstain": 0}
        scenarios = {}
        reward_sum = 0.0
        for case_seed in env.case_seeds:
            obs, _ = env.reset(options={"case_seed": case_seed})
            _, reward, _, _, info = env.step(policy(obs))
            counts[info["outcome"]] += 1
            scenario_counts = scenarios.setdefault(
                info["scenario"], {"valid": 0, "invalid_choice": 0, "invalid": 0, "abstain": 0}
            )
            scenario_counts[info["outcome"]] += 1
            reward_sum += reward
        results[name] = {
            "cases": len(env.case_seeds),
            **counts,
            "mean_reward": reward_sum / len(env.case_seeds),
            "by_scenario": scenarios,
        }
    env.close()
    return results
