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
        # Automatically forbid drawing oneself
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
