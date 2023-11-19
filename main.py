import input_output
import core
import validation


def main():
    constraints = input_output.read_constraints("./input/example-constraints.json")
    valid_constraints = validation.validate_constraints(constraints)

    dispatcher = core.SecretSantaDispatcher(
        constraints=valid_constraints,
    )
    dispatcher.run()
    dispatcher.print_combinations()

    sample = dispatcher.get_random_sample()
    print(sample)

    input_output.export_sample(sample, "./export")


if __name__ == "__main__":
    main()
