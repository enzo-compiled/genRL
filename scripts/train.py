"""Entrena DQN en escenarios sintéticos o con evidencias explícitas."""

import argparse
from pathlib import Path

from genrl.agent.masked_dqn import MaskedDQN, RowPolicy
from genrl.env.repeat_env import RepeatResolutionEnv
from genrl.graph.evidence_config import ensure_output_safe, load_evidence_config, load_evidence_list


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timesteps", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output", default="checkpoints/dqn_base_local.zip")
    parser.add_argument("--pretrained")
    parser.add_argument("--scenario", choices=("independent", "coupled", "evidence"), default="independent")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--case-config", help="Archivo JSON de entradas para evidence")
    group.add_argument("--case-list", help="JSON con rutas de casos de entrenamiento")
    parser.add_argument("--device", default="auto", help="Dispositivo PyTorch, por ejemplo cpu o cuda")
    args = parser.parse_args()
    if args.timesteps <= 0:
        parser.error("--timesteps debe ser positivo")
    if (args.scenario == "evidence") != bool(args.case_config or args.case_list):
        parser.error("--case-config o --case-list es obligatorio solo con --scenario evidence")
    case = cases = None
    if args.case_config or args.case_list:
        try:
            if args.case_list:
                cases, inputs, _ = load_evidence_list(args.case_list)
            else:
                case, inputs = load_evidence_config(args.case_config)
            if args.pretrained:
                pretrained = Path(args.pretrained)
                if not pretrained.exists():
                    pretrained = Path(str(pretrained) + ".zip")
                inputs.add(pretrained)
            ensure_output_safe(args.output, inputs)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
    env = RepeatResolutionEnv(scenario=args.scenario, evidence_case=case, evidence_cases=cases)
    try:
        if args.pretrained:
            model = MaskedDQN.load(args.pretrained, env=env, device=args.device)
        else:
            model = MaskedDQN(RowPolicy, env, learning_starts=100, target_update_interval=250,
                              seed=args.seed, verbose=1, device=args.device)
        model.learn(args.timesteps, reset_num_timesteps=args.pretrained is None)
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        model.save(args.output)
    finally:
        env.close()


if __name__ == "__main__":
    main()
