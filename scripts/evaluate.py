"""Evalúa un DQN en casos sintéticos o un caso de evidencias."""

import argparse
import json
import sys

from genrl.agent.masked_dqn import MaskedDQN
from genrl.env.reporting import audit_zones, print_zone_audit
from genrl.env.repeat_env import RepeatResolutionEnv
from genrl.graph.evidence_config import load_evidence_config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model")
    parser.add_argument("--scenario", choices=("independent", "coupled", "evidence"), default="independent")
    parser.add_argument("--case-config", help="Archivo JSON de entradas para evidence")
    parser.add_argument("--device", default="auto", help="Dispositivo PyTorch, por ejemplo cpu o cuda")
    args = parser.parse_args()
    if (args.scenario == "evidence") != bool(args.case_config):
        parser.error("--case-config es obligatorio solo con --scenario evidence")
    case = None
    if args.case_config:
        try:
            case, _ = load_evidence_config(args.case_config)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
    env = RepeatResolutionEnv(seeds=range(500, 600), scenario=args.scenario, evidence_case=case)
    try:
        model = MaskedDQN.load(args.model, env=env, device=args.device)
        correct = errors = 0
        statuses = {"compatible": 0, "incompatible": 0, "indeterminada": 0}
        continuity = []
        seeds = (env.seeds[0],) if args.scenario == "evidence" else env.seeds
        for seed in seeds:
            obs, _ = env.reset(options={"case_seed": seed})
            expected_zones = [zone["id"] for zone in env.zones]
            done = False
            while not done:
                action, _ = model.predict(obs, deterministic=True)
                obs, _, terminated, truncated, info = env.step(action)
                if args.scenario == "evidence":
                    if info["invalid"]:
                        raise RuntimeError("La política seleccionó una acción enmascarada")
                    statuses[info["join_status"]] += 1
                    before, after = info["continuity_before"], info["continuity_after"]
                    continuity.append({
                        "n50_before": before.n50, "n50_after": after.n50,
                        "status_before": before.status, "status_after": after.status,
                        "reason_before": before.reason, "reason_after": after.reason,
                        "path_lengths_before": before.path_lengths, "path_lengths_after": after.path_lengths,
                        "normalized_delta": info["continuity_delta"],
                    })
                else:
                    correct += int(info.get("correct", False))
                    errors += int(info.get("correct") is False)
                done = terminated or truncated
        if args.scenario == "evidence":
            audit = audit_zones(expected_zones, [item["zone"] for item in env.history], truncated)
            print_zone_audit(audit, "Resumen de evaluación DQN")
            print(f"Uniones: compatible={statuses['compatible']}, "
                  f"incompatible={statuses['incompatible']}, "
                  f"indeterminada={statuses['indeterminada']}", file=sys.stderr)
            print(json.dumps({"cases": 1, "join_status": statuses, "continuity": continuity,
                              "zone_audit": audit}, ensure_ascii=False))
        else:
            print(f"Casos: {len(seeds)}, transiciones correctas: {correct}, incorrectas: {errors}")
    finally:
        env.close()


if __name__ == "__main__":
    main()
