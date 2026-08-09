from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_PORT = 8787
DEFAULT_PERMISSIONS = {
    "fs_list": "allow",
    "fs_read": "allow",
    "fs_write": "ask",
}


def default_home_dir() -> str:
    return os.environ.get("AOS_HOME", str(Path.home() / ".aos"))


@dataclass
class Config:
    home_dir: str = field(default_factory=default_home_dir)
    daemon_host: str = "127.0.0.1"
    daemon_port: int = DEFAULT_PORT
    model: str = "mock"
    log_level: str = "INFO"
    max_steps: int = 8
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:3000"])
    permissions: dict[str, str] = field(default_factory=dict)

    @property
    def workspace_root(self) -> str:
        return str(Path(self.home_dir) / "workspaces")

    @property
    def db_path(self) -> str:
        return str(Path(self.home_dir) / "aos.db")

    @property
    def config_path(self) -> str:
        return str(Path(self.home_dir) / "config.toml")

    def ensure_dirs(self) -> None:
        Path(self.home_dir).mkdir(parents=True, exist_ok=True)
        Path(self.workspace_root).mkdir(parents=True, exist_ok=True)


def load_config() -> Config:
    cfg = Config()
    cfg.ensure_dirs()
    path = Path(cfg.config_path)
    if path.exists():
        try:
            with path.open("rb") as f:
                raw = tomllib.load(f)
            _apply_toml(cfg, raw)
        except (tomllib.TOMLDecodeError, OSError):
            # Never brick boot on a bad config: fall back to defaults.
            pass
    if not cfg.permissions:
        cfg.permissions = dict(DEFAULT_PERMISSIONS)
    return cfg


def _apply_toml(cfg: Config, raw: dict) -> None:
    if "daemon" in raw:
        daemon = raw["daemon"]
        if "host" in daemon:
            cfg.daemon_host = str(daemon["host"])
        if "port" in daemon:
            cfg.daemon_port = int(daemon["port"])
        if "cors_origins" in daemon:
            cfg.cors_origins = [str(o) for o in daemon["cors_origins"]]
    if "model" in raw:
        cfg.model = str(raw["model"])
    if "log_level" in raw:
        cfg.log_level = str(raw["log_level"])
    if "max_steps" in raw:
        cfg.max_steps = int(raw["max_steps"])
    if "permissions" in raw:
        perms = raw["permissions"]
        if isinstance(perms, dict):
            cfg.permissions = {str(k): str(v) for k, v in perms.items()}
