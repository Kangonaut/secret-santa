from pathlib import Path

import core
import input_output
import validation

CONFIG_PATH = Path.cwd() / "input" / "constraints-2025.json"
EXPORT_DIR = Path.cwd() / "export"


def main():
    # input
    print(f"using config file at: {CONFIG_PATH}")
    constraints = input_output.read_constraints(CONFIG_PATH)
    valid_constraints = validation.validate_constraints(constraints)

    # calc
    print(f"calculate possible combinations ...")
    dispatcher = core.SecretSantaDispatcher(
        constraints=valid_constraints,
    )
    dispatcher.run()

    print(f"draw random combination ...")
    sample = dispatcher.get_random_sample()

    # output
    print(f"saving output to: {EXPORT_DIR}")
    input_output.export_sample(sample, EXPORT_DIR)


if __name__ == "__main__":
    main()
