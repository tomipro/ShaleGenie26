from __future__ import annotations


def score_candidate(
    predicted_12mo_oil: float,
    interference_score: float,
    spacing_penalty: float,
    interference_weight: float,
    spacing_weight: float,
) -> float:
    """
    Transparent heuristic score used for optimization.

    final_score = predicted_12mo_oil
                - interference_weight * interference_score
                - spacing_weight * spacing_penalty

    This is an empirical ranking score, not a reservoir-physics optimum.
    """
    pred = max(float(predicted_12mo_oil), 0.0)
    interference = max(float(interference_score), 0.0)
    spacing = max(float(spacing_penalty), 0.0)

    return pred - float(interference_weight) * interference - float(spacing_weight) * spacing
