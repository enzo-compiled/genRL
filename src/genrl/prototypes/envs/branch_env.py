"""Entorno sintetico de bifurcaciones con evidencia ruidosa por rama.

Cada episodio usa un grafo distinto, generado a partir de una semilla de un
conjunto dado. Esto permite separar grafos de entrenamiento, validacion y
prueba. Es un modelo didactico: el "soporte" de cada rama es un numero
sintetico, no una medida biologica.
"""

import random

import gymnasium as gym
import numpy as np

SPLITS = {
    "train": range(0, 100),
    "val": range(100, 120),
    "test": range(200, 300),
}


class BranchEnv(gym.Env):
    """Recorre una cadena de bifurcaciones eligiendo una rama en cada una.

    En cada nivel hay una rama correcta y entre 1 y max_branches - 1 ramas
    falsas, que terminan el episodio. La observacion lista, para cada posicion
    de rama, [existe, soporte]; el orden de las ramas es aleatorio, por lo que
    la posicion no informa. La verdad solo se usa para calcular la recompensa.
    """

    metadata = {"render_modes": []}

    def __init__(
        self,
        graph_seeds=SPLITS["train"],
        max_branches=3,
        min_depth=3,
        max_depth=6,
        true_support=0.7,
        false_support=0.4,
        noise=0.15,
    ):
        super().__init__()
        graph_seeds = [int(s) for s in graph_seeds]
        if not graph_seeds:
            raise ValueError("graph_seeds no puede estar vacio")
        if max_branches < 2:
            raise ValueError("max_branches debe ser al menos 2")
        if not 1 <= min_depth <= max_depth:
            raise ValueError("se requiere 1 <= min_depth <= max_depth")
        if noise < 0:
            raise ValueError("noise no puede ser negativo")

        self._graph_seeds = graph_seeds
        self.max_branches = max_branches
        self.min_depth = min_depth
        self.max_depth = max_depth
        self.true_support = true_support
        self.false_support = false_support
        self.noise = noise
        self.max_steps = 3 * max_depth

        self.action_space = gym.spaces.Discrete(max_branches)
        self.observation_space = gym.spaces.Box(0.0, 1.0, (2 * max_branches,), np.float32)
        self._levels = []
        self._depth = 0
        self._steps = 0
        self._episode_done = True

    def _build_graph(self, graph_seed):
        rng = random.Random(graph_seed)
        levels = []
        for _ in range(rng.randint(self.min_depth, self.max_depth)):
            count = rng.randint(2, self.max_branches)
            branches = [(True, self._support(rng, self.true_support))]
            branches += [(False, self._support(rng, self.false_support)) for _ in range(count - 1)]
            rng.shuffle(branches)
            levels.append(branches)
        return levels

    def _support(self, rng, mean):
        return min(1.0, max(0.0, rng.gauss(mean, self.noise)))

    def _observation(self):
        obs = np.zeros(2 * self.max_branches, dtype=np.float32)
        for i, (_, support) in enumerate(self._levels[self._depth]):
            obs[2 * i] = 1.0
            obs[2 * i + 1] = support
        return obs

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        graph_seed = int(self.np_random.choice(self._graph_seeds))
        self._levels = self._build_graph(graph_seed)
        self._depth = 0
        self._steps = 0
        self._episode_done = False
        return self._observation(), {"graph_seed": graph_seed}

    def step(self, action):
        if self._episode_done:
            raise RuntimeError("Es necesario llamar a reset() antes de step().")
        if not self.action_space.contains(action):
            raise ValueError(f"Accion fuera del espacio permitido: {action!r}")

        branches = self._levels[self._depth]
        self._steps += 1
        invalid = action >= len(branches)
        reached_goal = False
        terminated = False
        if invalid:
            reward = -0.2
        elif not branches[action][0]:
            reward, terminated = -1.0, True
        else:
            self._depth += 1
            if self._depth == len(self._levels):
                reward, terminated, reached_goal = 1.0, True, True
            else:
                reward = -0.01

        truncated = self._steps >= self.max_steps and not terminated
        self._episode_done = terminated or truncated
        # Tras terminar no hay mas niveles; se devuelve un vector vacio.
        obs = np.zeros(2 * self.max_branches, np.float32) if terminated else self._observation()
        info = {"invalid_action": invalid, "reached_goal": reached_goal}
        return obs, reward, terminated, truncated, info
