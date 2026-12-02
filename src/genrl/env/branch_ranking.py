"""Entorno para ordenar bifurcaciones sin modificar el grafo."""

import gymnasium as gym
import numpy as np

from genrl.graph.branch_inventory import inventory_branches
from genrl.graph.gfa_parser import load_gfa


def load_ranking_cases(paths):
    cases = []
    for path in paths:
        branches = inventory_branches(load_gfa(path))
        scored = [branch for branch in branches if branch["numero_entradas"] > 0]
        unscored = [branch for branch in branches if branch["numero_entradas"] == 0]
        if not scored:
            raise ValueError(f"{path}: no hay bifurcaciones con entradas para jerarquizar")
        cases.append({"path": str(path), "branches": scored, "unscored": unscored})
    if not cases:
        raise ValueError("Se necesita al menos un grafo")
    return cases


def branch_id(branch):
    return f"{branch['segmento']}{branch['orientacion']}"


def branch_product(branch):
    return branch["numero_entradas"] * branch["numero_salidas"]


class BranchRankingEnv(gym.Env):
    """Observa todas las candidatas puntuables; elimina únicamente la elegida."""

    def __init__(self, cases, capacity=512):
        super().__init__()
        if not cases or capacity < 1:
            raise ValueError("Se necesitan casos y capacidad positiva")
        for case in cases:
            if not case["branches"] or len(case["branches"]) > capacity:
                raise ValueError(f"{case['path']}: {len(case['branches'])} candidatas puntuables; "
                                 f"capacidad {capacity}")
        self.cases = cases
        self.capacity = capacity
        self.action_space = gym.spaces.Discrete(capacity)
        self.observation_space = gym.spaces.Box(0.0, 1.0, (capacity, 4), dtype=np.float32)
        self.remaining = []
        self.history = []
        self._done = True

    def _observe(self):
        observation = np.zeros((self.capacity, 4), dtype=np.float32)
        for index, branch in enumerate(self.remaining):
            entries = branch["numero_entradas"]
            exits = branch["numero_salidas"]
            observation[index] = (1, entries / (entries + 1), exits / (exits + 1),
                                  2 / branch_product(branch))
        return observation

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        options = options or {}
        if set(options) - {"case_index"}:
            raise ValueError("Opciones desconocidas")
        index = options.get("case_index")
        if index is None:
            index = int(self.np_random.integers(len(self.cases)))
        if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(self.cases):
            raise ValueError("case_index fuera del conjunto")
        case = self.cases[index]
        order = self.np_random.permutation(len(case["branches"]))
        self.remaining = [case["branches"][i] for i in order]
        self.history = []
        self._done = False
        return self._observe(), {"case_index": index, "sin_puntuacion": len(case["unscored"])}

    def step(self, action):
        if self._done:
            raise RuntimeError("Llame a reset antes de step")
        if not self.action_space.contains(action):
            raise ValueError("Acción fuera del espacio de acciones")
        if int(action) >= len(self.remaining):
            return self._observe(), -1.0, False, False, {"invalid": True}
        branch = self.remaining.pop(int(action))
        score = branch_product(branch)
        reward = 2.0 / score
        self.history.append({"zona": branch_id(branch), "producto": score, "recompensa": reward})
        self._done = not self.remaining
        return self._observe(), reward, self._done, False, {
            "zona": branch_id(branch), "producto": score, "invalid": False,
        }
