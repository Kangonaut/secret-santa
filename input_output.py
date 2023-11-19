import json
from datetime import datetime
import os


def read_constraints(path: str) -> dict[str, list[str]]:
    with open(path, "r") as file:
        return json.load(file)


def export_sample(sample: dict[str, str], dir_path: str) -> None:
    # create sub-folder
    now = datetime.now()
    sub_dir_path: str = os.path.join(dir_path, now.isoformat())
    os.mkdir(sub_dir_path)

    # create documents
    for santa, antas in sample.items():
        file_path = os.path.join(sub_dir_path, f"{santa}.secret")
        with open(file_path, "w+") as file:
            content: list[str] = [
                f"Moin {santa},\n\n",
                f"dies ist dein Wichtel: {antas}\n\n",
                f"Mfg Santa",
            ]
            file.writelines(content)
