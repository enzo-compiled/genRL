"""Muestreo explícito de ventanas para grafos con muchas bifurcaciones."""

import gymnasium as gym

from genrl.env.branch_ranking import BranchRankingEnv
from genrl.graph.branch_inventory import inventory_branches
from genrl.graph.gfa_parser import load_gfa


def load_window_cases(paths):
    """Conserva solo los datos que necesita el ranking para limitar memoria."""
    cases = []
    for path in paths:
        branches = inventory_branches(load_gfa(path))
        scored = []
        unscored = []
        for branch in branches:
            compact = {key: branch[key] for key in
                       ("segmento", "orientacion", "numero_entradas", "numero_salidas")}
            (scored if compact["numero_entradas"] else unscored).append(compact)
        if not scored:
            raise ValueError(f"{path}: no hay bifurcaciones con entradas para jerarquizar")
        cases.append({"path": str(path), "branches": scored, "unscored": unscored})
    if not cases:
        raise ValueError("Se necesita al menos un grafo")
    return cases


class BranchRankingWindowsEnv(BranchRankingEnv):
    """Ordena una muestra sin reemplazo del grafo elegido para cada episodio."""

    def __init__(self, cases, capacity=512):
        if not cases or capacity < 1 or any(not case["branches"] for case in cases):
            raise ValueError("Se necesitan casos con candidatas y capacidad positiva")
        first = cases[0]
        super().__init__([{"path": first["path"], "branches": first["branches"][:capacity],
                           "unscored": first["unscored"]}], capacity)
        self.cases = cases
        self.episodes_by_case = [0] * len(cases)
        self.sampled_by_case = [set() for _ in cases]
        self._case_order = []
        self._next_case = 0

    def reset(self, *, seed=None, options=None):
        gym.Env.reset(self, seed=seed)
        options = options or {}
        if set(options) - {"case_index"}:
            raise ValueError("Opciones desconocidas")
        if seed is not None:
            self._case_order = []
            self._next_case = 0
        index = options.get("case_index")
        if index is None:
            if self._next_case >= len(self._case_order):
                self._case_order = self.np_random.permutation(len(self.cases)).tolist()
                self._next_case = 0
            index = self._case_order[self._next_case]
            self._next_case += 1
        if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(self.cases):
            raise ValueError("case_index fuera del conjunto")
        case = self.cases[index]
        size = min(self.capacity, len(case["branches"]))
        selected = self.np_random.choice(len(case["branches"]), size=size, replace=False)
        self.remaining = [case["branches"][int(i)] for i in selected]
        self.episodes_by_case[index] += 1
        self.sampled_by_case[index].update(int(i) for i in selected)
        self.history = []
        self._done = False
        return self._observe(), {
            "case_index": index,
            "sin_puntuacion": len(case["unscored"]),
            "total_puntuables": len(case["branches"]),
            "tamano_ventana": size,
        }
