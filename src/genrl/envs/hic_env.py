"""Experimento sintetico de priorizacion con evidencia de grafo y Hi-C."""

from __future__ import annotations

import random
from dataclasses import dataclass

import gymnasium as gym
import numpy as np


SPLITS = {
    "train": range(0, 400),
    "val": range(400, 500),
    "test": range(500, 600),
}
FEATURES_PER_BRANCH = 4
SCENARIOS = ("single", "multiple", "missing", "conflict")


@dataclass(frozen=True)
class Candidate:
    """Una rama sintetica; valid solo se usa para evaluar la decision."""

    valid: bool
    graph_support: float
    hic_support: float | None


class HiCBranchEnv(gym.Env):
    """Prioriza una rama o se abstiene en una bifurcacion sintetica."""

    metadata = {"render_modes": []}
    max_branches = 3
    abstain_action = 3

    def __init__(self, case_seeds=SPLITS["train"]):
        super().__init__()
        self.case_seeds = tuple(case_seeds)
        if not self.case_seeds or any(
            isinstance(seed, bool) or not isinstance(seed, int) or seed < 0
            for seed in self.case_seeds
        ):
            raise ValueError("case_seeds debe contener enteros no negativos")
        self.action_space = gym.spaces.Discrete(self.max_branches + 1)
        self.observation_space = gym.spaces.Box(
            0.0, 1.0, shape=(self.max_branches * FEATURES_PER_BRANCH,), dtype=np.float32
        )
        self._candidates = ()
        self._scenario = None
        self._done = True

    @staticmethod
    def _support(rng, mean):
        return min(1.0, max(0.0, rng.gauss(mean, 0.18)))

    def _build_case(self, case_seed):
        rng = random.Random(case_seed)
        scenario = SCENARIOS[case_seed % len(SCENARIOS)]
        count = rng.randint(2, self.max_branches)
        valid = [True, True] if scenario == "multiple" else [True]
        valid.extend([False] * (count - len(valid)))
        hic_favored = valid.index(False) if scenario == "conflict" else None
        candidates = []
        for i, is_valid in enumerate(valid):
            graph = self._support(rng, 0.65 if is_valid else 0.35)
            if scenario == "missing":
                hic = None
            else:
                supported = i == hic_favored if hic_favored is not None else is_valid
                hic = self._support(rng, 0.7 if supported else 0.3)
            candidates.append(Candidate(is_valid, graph, hic))
        rng.shuffle(candidates)
        return scenario, tuple(candidates)

    def _observation(self):
        observation = np.zeros(self.observation_space.shape, dtype=np.float32)
        for i, candidate in enumerate(self._candidates):
            offset = i * FEATURES_PER_BRANCH
            observation[offset] = 1.0
            observation[offset + 1] = candidate.graph_support
            if candidate.hic_support is not None:
                observation[offset + 2] = 1.0
                observation[offset + 3] = candidate.hic_support
        return observation

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        options = {} if options is None else options
        if set(options) - {"case_seed"}:
            raise ValueError("opciones desconocidas")
        case_seed = options.get("case_seed")
        if case_seed is None:
            case_seed = self.case_seeds[int(self.np_random.integers(len(self.case_seeds)))]
        elif isinstance(case_seed, bool) or not isinstance(case_seed, int) or case_seed not in self.case_seeds:
            raise ValueError("case_seed no pertenece al conjunto de este entorno")
        self._scenario, self._candidates = self._build_case(case_seed)
        self._done = False
        return self._observation(), {"case_seed": case_seed}

    def step(self, action):
        if self._done:
            raise RuntimeError("Es necesario llamar a reset() antes de step().")
        if not self.action_space.contains(action):
            raise ValueError(f"Accion fuera del espacio permitido: {action!r}")

        if action == self.abstain_action:
            outcome, reward = "abstain", 0.2
        elif action >= len(self._candidates):
            outcome, reward = "invalid", -1.0
        elif self._candidates[action].valid:
            outcome, reward = "valid", 1.0
        else:
            outcome, reward = "invalid_choice", -1.0

        self._done = True
        info = {"outcome": outcome, "scenario": self._scenario}
        return self._observation(), reward, True, False, info
