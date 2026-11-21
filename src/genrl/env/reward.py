"""Recompensa sintética: los términos no estiman métricas biológicas reales."""


def resolution_reward(correct, gain, initial_count):
    return float(correct) + 0.5 / initial_count + gain - 8.0 * (not correct) - 0.05


def invalid_reward():
    return -0.55


def evidence_reward(status, ambiguity_reduction, continuity_before, continuity_after, total_length):
    """Recompensa geométrica; los términos indeterminados no se sustituyen por éxito."""
    validity = 1.0 if status == "compatible" else 0.0
    penalty = 8.0 if status == "incompatible" else 0.0
    continuity = None
    if (continuity_before.n50 is not None and continuity_after.n50 is not None
            and total_length is not None and total_length > 0):
        continuity = (continuity_after.n50 - continuity_before.n50) / total_length
    reward = validity + 0.5 * ambiguity_reduction + (continuity if continuity is not None else 0.0) - penalty - 0.05
    return reward, continuity
