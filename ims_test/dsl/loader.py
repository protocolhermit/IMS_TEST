"""YAML scenario loader and exporter."""
from pathlib import Path
from typing import Optional, Union
import yaml
from .models import TestCase


def load_yaml_scenario(source: Union[str, Path]) -> TestCase:
    """Loads a TestCase from a YAML string or file path.

    Args:
        source: File path (str or Path) or YAML string content.

    Returns:
        A validated TestCase instance.
    """
    content: str
    if isinstance(source, Path) or (isinstance(source, str) and "\n" not in source and Path(source).is_file()):
        content = Path(source).read_text(encoding="utf-8")
    else:
        content = str(source)

    data = yaml.safe_load(content)
    if not isinstance(data, dict):
        raise ValueError(f"Invalid YAML scenario: root must be a mapping/dict, got {type(data).__name__}")

    if "test_case" in data:
        if isinstance(data["test_case"], dict):
            merged = dict(data["test_case"])
            for k, v in data.items():
                if k != "test_case" and k not in merged:
                    merged[k] = v
            data = merged
        else:
            data = data["test_case"]
            if not isinstance(data, dict):
                raise ValueError(f"Invalid YAML scenario: root must be a mapping/dict, got {type(data).__name__}")

    return TestCase.model_validate(data)


def dump_yaml_scenario(test_case: TestCase, destination: Optional[Union[str, Path]] = None) -> str:
    """Dumps a TestCase to a YAML formatted string and optionally writes to a file.

    Args:
        test_case: The TestCase instance to serialize.
        destination: Optional destination file path.

    Returns:
        The YAML string representation wrapped under 'test_case'.
    """
    raw_dict = {"test_case": test_case.model_dump(mode="json", exclude_none=True)}
    yaml_str = yaml.dump(raw_dict, sort_keys=False)

    if destination:
        dest_path = Path(destination)
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        dest_path.write_text(yaml_str, encoding="utf-8")

    return yaml_str
