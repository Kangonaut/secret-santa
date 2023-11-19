import input_output
import core
import validation


def main():
    # input
    constraints = input_output.read_constraints("./input/constraints-2023.json")
    valid_constraints = validation.validate_constraints(constraints)

    # calc
    dispatcher = core.SecretSantaDispatcher(
        constraints=valid_constraints,
    )
    dispatcher.run()
    sample = dispatcher.get_random_sample()

    # output
    input_output.export_sample(sample, "./export")


if __name__ == "__main__":
    main()
