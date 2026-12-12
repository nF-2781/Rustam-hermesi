"""Local JSON state for the HR recruitment workflow.

The store is a plain file in a writable directory. It never talks to the MARS
backend or any production database.
"""
from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

DEFAULT_DIR = Path(__file__).resolve().parent / "state"


class Store:
    def __init__(self, directory: str | Path | None = None):
        base = directory or os.environ.get("MARS_HR_STATE_DIR") or DEFAULT_DIR
        self.directory = Path(base)
        self.path = self.directory / "workflow_state.json"
        self.directory.mkdir(parents=True, exist_ok=True)

    def load(self) -> dict:
        if not self.path.exists():
            return {"schema_version": 1, "test_mode": True, "vacancies": {}, "sequence": 0}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save(self, state: dict) -> None:
        payload = json.dumps(state, ensure_ascii=False, indent=2)
        with NamedTemporaryFile("w", encoding="utf-8", delete=False, dir=self.directory,
                                suffix=".tmp") as handle:
            handle.write(payload)
            temp = Path(handle.name)
        temp.replace(self.path)

    def next_id(self, state: dict, today: date | None = None) -> str:
        state["sequence"] = int(state.get("sequence", 0)) + 1
        stamp = (today or date.today()).strftime("%Y%m%d")
        return f"VAC-TEST-{stamp}-{state['sequence']:04d}"
