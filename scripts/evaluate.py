"""Evalúa un DQN de zonas en casos sintéticos reservados."""

import argparse

from genrl.agent.masked_dqn import MaskedDQN
from genrl.env.repeat_env import RepeatResolutionEnv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model")
    parser.add_argument("--scenario", choices=("independent", "coupled"), default="independent")
    args = parser.parse_args()
    env = RepeatResolutionEnv(seeds=range(500, 600), scenario=args.scenario)
    model = MaskedDQN.load(args.model, env=env)
    correct = errors = 0
    for seed in env.seeds:
        obs, _ = env.reset(options={"case_seed": seed})
        done = False
        while not done:
            action, _ = model.predict(obs, deterministic=True)
            obs, _, terminated, truncated, info = env.step(action)
            correct += int(info.get("correct", False))
            errors += int(info.get("correct") is False)
            done = terminated or truncated
    print(f"Casos: {len(env.seeds)}, transiciones correctas: {correct}, incorrectas: {errors}")
    env.close()


if __name__ == "__main__":
    main()
