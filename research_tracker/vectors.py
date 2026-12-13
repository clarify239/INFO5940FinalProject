import math


def check_vector(vector: list[float], dimension: int | None = None) -> None:
    if not vector:
        raise ValueError("Vectors must not be empty.")
    if dimension is not None and len(vector) != dimension:
        raise ValueError("Vector dimensions do not match.")
    for value in vector:
        if not math.isfinite(value):
            raise ValueError("Vector values must be finite.")
    magnitude = math.hypot(*vector)
    if magnitude == 0 or not math.isfinite(magnitude):
        raise ValueError("Vector magnitude must be finite and nonzero.")


def unit_vector(vector: list[float]) -> list[float]:
    check_vector(vector)
    magnitude = math.hypot(*vector)
    result = []
    for value in vector:
        result.append(value / magnitude)
    return result


def cosine(left: list[float], right: list[float]) -> float:
    check_vector(right, len(left))
    first = unit_vector(left)
    second = unit_vector(right)
    score = 0.0
    for left_value, right_value in zip(first, second):
        score += left_value * right_value
    return score
