"""Entorno secuencial sobre casos sintéticos con cambios solo en memoria."""

from copy import deepcopy

import gymnasium as gym
import numpy as np

from genrl.env.reward import evidence_reward, invalid_reward, resolution_reward
from genrl.graph.continuity import graph_continuity
from genrl.graph.coupled import apply_effects, episode_zones, make_coupled_case, select_path
from genrl.graph.evidence_case import EvidenceCase, _link_for
from genrl.graph.feature_builder import F, K, build_features
from genrl.graph.synthetic import make_case
from genrl.reference.verifier import check_join


class RepeatResolutionEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, seeds=range(400), scenario="independent", evidence_case=None, evidence_cases=None):
        super().__init__()
        self.seeds = tuple(seeds)
        if not self.seeds or any(isinstance(s, bool) or not isinstance(s, int) or s < 0 for s in self.seeds):
            raise ValueError("seeds debe contener enteros no negativos")
        if scenario not in ("independent", "coupled", "evidence"):
            raise ValueError("Escenario desconocido")
        if evidence_cases is not None:
            if evidence_case is not None or scenario != "evidence":
                raise ValueError("evidence_cases solo se admite para evidence y sin evidence_case")
            evidence_cases = tuple(evidence_cases)
            if not evidence_cases or not all(isinstance(case, EvidenceCase) for case in evidence_cases):
                raise ValueError("evidence_cases debe contener casos válidos")
        elif scenario == "evidence" and isinstance(evidence_case, EvidenceCase):
            evidence_cases = (evidence_case,)
        elif scenario == "evidence" or evidence_case is not None:
            raise ValueError("evidence_case es obligatorio solo para el escenario evidence")
        self.scenario = scenario
        self._evidence_cases = evidence_cases
        self._evidence_case = evidence_case
        self._base_case = make_coupled_case() if scenario == "coupled" else None
        self.action_space = gym.spaces.Discrete(K)
        self.observation_space = gym.spaces.Box(-10, 10, (K, F), dtype=np.float32)
        self._done = True
        self.zones = []
        self.history = []

    def _observe(self):
        matrix, ids = build_features([z for z in self.zones if z["id"] not in self._resolved])
        self._visible = ids
        return matrix

    def get_action_mask(self):
        mask = np.zeros(K, dtype=np.int8)
        mask[:len(self._visible)] = 1
        return mask

    @property
    def visible_zone_ids(self):
        """Identificadores de las filas visibles en la observación actual."""
        return tuple(self._visible)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        options = {} if options is None else options
        if set(options) - {"case_seed", "case_index"}:
            raise ValueError("Opciones desconocidas")
        if "case_index" in options and self._evidence_cases is None:
            raise ValueError("case_index solo se admite en evidence")
        case_seed = options.get("case_seed")
        if case_seed is None:
            case_seed = self.seeds[int(self.np_random.integers(len(self.seeds)))]
        if isinstance(case_seed, bool) or not isinstance(case_seed, int) or case_seed not in self.seeds:
            raise ValueError("case_seed fuera del conjunto")
        case_index = None
        if self._evidence_cases is not None:
            case_index = options.get("case_index")
            if case_index is None:
                case_index = (0 if len(self._evidence_cases) == 1
                              else int(self.np_random.integers(len(self._evidence_cases))))
            if (isinstance(case_index, bool) or not isinstance(case_index, int)
                    or not 0 <= case_index < len(self._evidence_cases)):
                raise ValueError("case_index fuera del conjunto")
            self._evidence_case = self._evidence_cases[case_index]
            self.zones = [{"id": name, "features": list(features), "ambiguity": ambiguity, "candidate": candidate}
                          for name, features, ambiguity, candidate in self._evidence_case.zones]
        elif self._base_case is None:
            self.zones = deepcopy(make_case(case_seed))
        else:
            self.zones = episode_zones(self._base_case)
        self._resolved = set()
        self.history = []
        self._joins = []
        self._initial_count = len(self.zones)
        self._steps = 0
        self._done = False
        obs = self._observe()
        info = {"action_mask": self.get_action_mask(), "case_seed": case_seed}
        if case_index is not None:
            info["case_index"] = case_index
        return obs, info

    def step(self, action):
        if self._done:
            raise RuntimeError("Llame a reset antes de step")
        if not self.action_space.contains(action):
            raise ValueError("Acción fuera del espacio")
        self._steps += 1
        if not self.get_action_mask()[action]:
            reward = invalid_reward()
            info = {"invalid": True}
        else:
            zone = next(z for z in self.zones if z["id"] == self._visible[action])
            if self._evidence_case is not None:
                case = self._evidence_case
                candidate = zone["candidate"]
                expected_overlap = None
                if case.join_overlap_mode == "exact":
                    expected_overlap = int(_link_for(case.graph, candidate).overlap[:-1])
                result = check_join(candidate.left, candidate.right, placements=case.placements,
                                    reference=case.reference, max_gap=case.max_gap, max_overlap=case.max_overlap,
                                    expected_overlap=expected_overlap)
                before = graph_continuity(case.graph, self._joins)
                after = graph_continuity(case.graph, self._joins + [candidate])
                lengths = [segment.length for segment in case.graph.segments.values()]
                total = sum(lengths) if all(length is not None for length in lengths) else None
                reward, delta = evidence_reward(result.status, 1 / self._initial_count, before, after, total)
                self._joins.append(candidate)
                self._resolved.add(zone["id"])
                self.history.append({"zone": zone["id"], "candidate": candidate, "status": result.status})
                info = {"invalid": False, "join_status": result.status, "join_reason": result.reason,
                        "continuity_before": before, "continuity_after": after, "continuity_delta": delta}
            else:
                if self._base_case is None:
                    path, correct = zone["selected_path"], zone["is_correct"]
                else:
                    path = select_path(zone)
                    correct = path == zone["true_path"]
                self._resolved.add(zone["id"])
                self.history.append({"zone": zone["id"], "path": path, "correct": correct})
                if self._base_case is not None:
                    apply_effects(self._base_case, self.zones, self._resolved, path)
                reward = resolution_reward(correct, zone["gain"], self._initial_count)
                info = {"invalid": False, "correct": correct}
        obs = self._observe()
        terminated = not self._visible
        truncated = self._steps >= 2 * self._initial_count and not terminated
        self._done = terminated or truncated
        info["action_mask"] = self.get_action_mask()
        return obs, reward, terminated, truncated, info
