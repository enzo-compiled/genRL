"""Entorno didactico para explorar un grafo sintetico con Gymnasium."""
import gymnasium as gym


class GraphEnv(gym.Env):
    """Recorre un grafo fijo hasta llegar a la meta o a un callejon sin salida."""

    metadata = {"render_modes": []}

    # El orden de cada tupla determina que arista corresponde a cada accion.
    _GRAPH = ((1, 2), (3, 4), (4,), (5,), (), ())
    _START = 0
    _GOAL = 5

    def __init__(self, max_steps=10):
        super().__init__()
        if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps <= 0:
            raise ValueError("max_steps debe ser un entero positivo")

        self.observation_space = gym.spaces.Discrete(len(self._GRAPH))
        self.action_space = gym.spaces.Discrete(2)
        self.max_steps = max_steps
        self.state = None
        self._steps = 0
        self._episode_done = True

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.state = self._START
        self._steps = 0
        self._episode_done = False
        return self.state, {}

    def step(self, action):
        if self._episode_done:
            raise RuntimeError("Es necesario llamar a reset() antes de step().")
        if not self.action_space.contains(action):
            raise ValueError(f"Accion fuera del espacio permitido: {action!r}")

        neighbors = self._GRAPH[self.state]
        invalid_action = action >= len(neighbors)
        if invalid_action:
            reward = -0.2
        else:
            self.state = neighbors[action]
            if self.state == self._GOAL:
                reward = 1.0
            elif not self._GRAPH[self.state]:
                reward = -1.0
            else:
                reward = -0.01

        self._steps += 1
        terminated = self.state == self._GOAL or not self._GRAPH[self.state]
        truncated = self._steps >= self.max_steps and not terminated
        self._episode_done = terminated or truncated
        return self.state, reward, terminated, truncated, {"invalid_action": invalid_action}
