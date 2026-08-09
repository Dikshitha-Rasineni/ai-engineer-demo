import json
from pathlib import Path
from typing import Any


def save_json(
    data: list[dict[str, Any]],
    output_path: str,
) -> None:
    path = Path(output_path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            data,
            file,
            indent=2,
            ensure_ascii=False,
            default=str,
        )


def load_json(
    input_path: str,
) -> list[dict[str, Any]]:
    path = Path(input_path)

    if not path.exists():
        return []

    with path.open(
        "r",
        encoding="utf-8",
    ) as file:
        return json.load(file)