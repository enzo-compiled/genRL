"""Entrena el nuevo experimento sintético."""

import argparse
from pathlib import Path

from genrl.agent.masked_dqn import MaskedDQN, RowPolicy
from genrl.env.repeat_env import RepeatResolutionEnv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timesteps", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output", default="checkpoints/dqn_base_local.zip")
    parser.add_argument("--pretrained")
    parser.add_argument("--scenario", choices=("independent", "coupled"), default="independent")
    args = parser.parse_args()
    if args.timesteps <= 0:
        parser.error("--timesteps debe ser positivo")
    env = RepeatResolutionEnv(scenario=args.scenario)
    if args.pretrained:
        model = MaskedDQN.load(args.pretrained, env=env)
    else:
        model = MaskedDQN(RowPolicy, env, learning_starts=100, target_update_interval=250,
                          seed=args.seed, verbose=1)
    model.learn(args.timesteps, reset_num_timesteps=args.pretrained is None)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    model.save(args.output)
    env.close()


if __name__ == "__main__":
    main()
