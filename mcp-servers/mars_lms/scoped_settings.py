"""Read explicitly allowed private LMS account settings."""
import os
from pathlib import Path

SETTINGS = {"MARS_API_URL", "MARS_PHONE", "MARS_EMAIL", "MARS_PASSWORD", "MARS_ROLE"}
# Capture externally supplied settings before the legacy client loads its .env.
_EXPLICIT = {key: os.environ[key] for key in SETTINGS if key in os.environ}

def read_settings(file: Path, *, environment: bool = True) -> dict[str, str]:
    """Read only the private LMS connection settings."""
    values = {}
    if file.exists():
        for line in file.read_text(encoding="utf-8-sig").splitlines():
            if "=" not in line or line.lstrip().startswith("#"):
                continue
            key, value = line.split("=", 1)
            key, value = key.strip(), value.strip()
            if key in SETTINGS:
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                    value = value[1:-1]
                values[key] = value
    if environment:
        for key in SETTINGS:
            if key in os.environ:
                values[key] = os.environ[key]
    return values


def profile_settings() -> dict[str, str]:
    directory = Path(__file__).resolve().parent
    project = read_settings(directory.parents[1] / ".env", environment=False)
    project_has_account = (project.get("MARS_PHONE") or project.get("MARS_EMAIL")) and project.get("MARS_PASSWORD")
    settings = project if project_has_account else read_settings(directory / ".env", environment=False)
    if (_EXPLICIT.get("MARS_PHONE") or _EXPLICIT.get("MARS_EMAIL")) and _EXPLICIT.get("MARS_PASSWORD"):
        settings = {key: value for key, value in settings.items() if key not in {"MARS_PHONE", "MARS_EMAIL"}}
        settings.update(_EXPLICIT)
    elif "MARS_API_URL" in _EXPLICIT:
        settings["MARS_API_URL"] = _EXPLICIT["MARS_API_URL"]
    return settings


