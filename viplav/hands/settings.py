"""Settings in one small JSON file in the usual place for each OS. Missing keys use defaults."""

import json
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path


def data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        return base / "Viplav"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Viplav"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "viplav"


@dataclass
class Settings:
    model: str = "small"            # Whisper size: "base" for weak laptops, "large-v3-turbo" for strong ones
    compute_type: str = "int8"
    languages: list[str] = field(default_factory=lambda: ["en", "hi", "te", "mr"])
    main_language: str = "auto"     # "en", "hi", "te" or "mr": faster and more accurate than guessing
    require_wake: bool = True       # sentences must start with "Viplav"
    follow_up_seconds: float = 8.0  # after a command, the next one needs no wake word
    popup_x: int | None = None
    popup_y: int | None = None
    mic_device: str | None = None

    @property
    def path(self) -> Path:
        return data_dir() / "settings.json"

    @classmethod
    def load(cls) -> "Settings":
        s = cls()
        try:
            saved = json.loads(s.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return s
        known = {f.name for f in fields(cls)}
        for k, v in saved.items():
            if k in known:
                setattr(s, k, v)
        return s

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
