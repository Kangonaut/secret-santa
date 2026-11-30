import math
import random


def solve_secret_santa(exclusions: dict[str, set[str]]) -> dict[str, str]:
    participants = list(exclusions.keys())
    person_set = set(participants)

    if len(participants) < 2:
        raise ValueError("You need at least 2 participants.")

    clean_exclusions: dict[str, set[str]] = {}
    for santa, blocked in exclusions.items():
        unknown = set(blocked) - person_set
        if unknown:
            raise ValueError(
                f"Unknown person in exclusions for {santa}: {', '.join(sorted(unknown))}"
            )
        clean_exclusions[santa] = set(blocked) | {santa}

    # Assign the most constrained Santas first to prevent dead-ends
    order = sorted(participants, key=lambda p: len(clean_exclusions[p]), reverse=True)
    assignment: dict[str, str] = {}
    used_targets: set[str] = set()

    def backtrack(idx: int) -> bool:
        if idx == len(order):
            return True

        santa = order[idx]
        candidates = [
            person
            for person in participants
            if person not in clean_exclusions[santa] and person not in used_targets
        ]
        random.shuffle(candidates)

        for target in candidates:
            assignment[santa] = target
            used_targets.add(target)
            if backtrack(idx + 1):
                return True
            used_targets.remove(target)
            del assignment[santa]

        return False

    if not backtrack(0):
        raise ValueError(
            "No valid Secret Santa combination exists with these exclusions."
        )

    return assignment


def _ryser_permanent(matrix: list[list[int]]) -> int:
    """Compute the exact permanent of an m x m 0-1 matrix in O(m * 2^m) time."""
    m = len(matrix)
    if m == 0:
        return 1

    row_sums = [0] * m
    total = 0
    bits = 0

    for k in range(1, 1 << m):
        gray = k ^ (k >> 1)
        prev_gray = (k - 1) ^ ((k - 1) >> 1)
        diff = gray ^ prev_gray
        col = diff.bit_length() - 1

        if gray & diff:
            bits += 1
            for i in range(m):
                row_sums[i] += matrix[i][col]
        else:
            bits -= 1
            for i in range(m):
                row_sums[i] -= matrix[i][col]

        prod = math.prod(row_sums)
        if bits & 1:
            total -= prod
        else:
            total += prod

    return -total if (m & 1) else total


def analyze_secret_santa(exclusions: dict[str, set[str]]) -> dict:
    """Count exact valid outcomes and detect Santas whose target is 100% forced."""
    participants = sorted(exclusions.keys())
    n = len(participants)
    person_set = set(participants)

    if n < 2:
        return {
            "participant_count": n,
            "total_outcomes": 0,
            "exact": True,
            "solvable": False,
            "forced_santas": [],
        }

    clean_exclusions = {
        santa: (set(exclusions[santa]) & person_set) | {santa} for santa in participants
    }

    # For large groups (> 20), exact permanent counting becomes exponential; verify solvability instead
    if n > 20:
        try:
            solve_secret_santa(clean_exclusions)
            solvable = True
        except ValueError:
            solvable = False
        return {
            "participant_count": n,
            "total_outcomes": None,
            "exact": False,
            "solvable": solvable,
            "forced_santas": [],
        }

    allowed = [
        [0 if target in clean_exclusions[santa] else 1 for target in participants]
        for santa in participants
    ]

    total_outcomes = _ryser_permanent(allowed)
    if total_outcomes == 0:
        return {
            "participant_count": n,
            "total_outcomes": 0,
            "exact": True,
            "solvable": False,
            "forced_santas": [],
        }

    if total_outcomes == 1:
        return {
            "participant_count": n,
            "total_outcomes": 1,
            "exact": True,
            "solvable": True,
            "forced_santas": participants,
        }

    # Detect any Santa i whose target j appears in 100% of valid outcomes (perm(A^(i,j)) == total)
    forced_santas: list[str] = []
    for i, santa in enumerate(participants):
        allowed_cols = [j for j, val in enumerate(allowed[i]) if val == 1]
        if len(allowed_cols) == 1:
            forced_santas.append(santa)
            continue

        for j in allowed_cols:
            submatrix = [
                [allowed[r][c] for c in range(n) if c != j] for r in range(n) if r != i
            ]
            sub_perm = _ryser_permanent(submatrix)
            if sub_perm == total_outcomes:
                forced_santas.append(santa)
                break
            if 0 < sub_perm < total_outcomes:
                # Since row sub-permanents sum to total_outcomes, no target in row i can be 100% forced
                break

    return {
        "participant_count": n,
        "total_outcomes": total_outcomes,
        "exact": True,
        "solvable": True,
        "forced_santas": forced_santas,
    }
