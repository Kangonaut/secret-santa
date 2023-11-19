class ValidationException(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(self.message)


def validate_constraints(constraints: dict[str, list[str]]) -> dict[str, set[str]]:
    valid_constraints: dict[str, set[str]] = dict()

    person_set: set[str] = set(constraints.keys())
    for person in person_set:
        forbidden_atni_set = set(constraints[person])

        if person in forbidden_atni_set:
            raise ValidationException(
                message="a person is automatically forbidden to choose itself; DO NOT explicitly define this as a constraint"
            )

        for forbidden_atnas in forbidden_atni_set:
            if forbidden_atnas not in person_set:
                raise ValidationException(message=f"{forbidden_atnas} is not a valid person")

        # person successfully validated
        valid_constraints[person] = forbidden_atni_set

    return valid_constraints
