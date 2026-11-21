"""Entorno secuencial sobre casos sintéticos con cambios solo en memoria."""

from copy import deepcopy

import gymnasium as gym
import numpy as np

from genrl.env.reward import invalid_reward, resolution_reward
from genrl.graph.coupled import apply_effects, episode_zones, make_coupled_case, select_path
from genrl.graph.feature_builder import F, K, build_features
from genrl.graph.synthetic import make_case


class RepeatResolutionEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, seeds=range(400), scenario="independent"):
        super().__init__()
        self.seeds = tuple(seeds)
        if not self.seeds or any(isinstance(s, bool) or not isinstance(s, int) or s < 0 for s in self.seeds):
            raise ValueError("seeds debe contener enteros no negativos")
        if scenario not in ("independent", "coupled"):
            raise ValueError("Escenario desconocido")
        self.scenario = scenario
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

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        options = {} if options is None else options
        if set(options) - {"case_seed"}:
            raise ValueError("Opciones desconocidas")
        case_seed = options.get("case_seed")
        if case_seed is None:
            case_seed = self.seeds[int(self.np_random.integers(len(self.seeds)))]
        if isinstance(case_seed, bool) or not isinstance(case_seed, int) or case_seed not in self.seeds:
            raise ValueError("case_seed fuera del conjunto")
        if self._base_case is None:
            self.zones = deepcopy(make_case(case_seed))
        else:
            self.zones = episode_zones(self._base_case)
        self._resolved = set()
        self.history = []
        self._initial_count = len(self.zones)
        self._steps = 0
        self._done = False
        obs = self._observe()
        return obs, {"action_mask": self.get_action_mask(), "case_seed": case_seed}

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
