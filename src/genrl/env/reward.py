"""Recompensa sintética: los términos no estiman métricas biológicas reales."""


def resolution_reward(correct, gain, initial_count):
    return float(correct) + 0.5 / initial_count + gain - 8.0 * (not correct) - 0.05


def invalid_reward():
    return -0.55
