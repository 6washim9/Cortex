import sqlite3
from pathlib import Path

from aos.core.config import Config, load_config
from aos.core.db import DB
from aos.core.ids import new_session_id


def test_ids_are_unique():
    a, b = new_session_id(), new_session_id()
    assert a != b
    assert a.startswith("ses_")


def test_config_defaults(aos_home):
    cfg = Config()
    assert cfg.home_dir == str(aos_home)
    assert cfg.daemon_host == "127.0.0.1"
    assert cfg.daemon_port == 8787
    assert cfg.model == "mock"
    cfg.ensure_dirs()
    assert Path(cfg.workspace_root).is_dir()


def test_config_bad_toml_falls_back(aos_home):
    bad = Path(aos_home) / "config.toml"
    bad.write_text("not [valid toml {{{")
    cfg = load_config()
    assert cfg.model == "mock"


def test_db_roundtrip(aos_home):
    db = DB(str(Path(aos_home) / "aos.db"))
    sid = new_session_id()
    db.create_session(sid, "hello", "/tmp/ws")
    assert db.get_session(sid)["status"] == "running"
    db.set_session_status(sid, "completed")
    assert db.get_session(sid)["status"] == "completed"
    db.add_message("m1", sid, "assistant", "hi")
    assert db.list_messages(sid)[0]["content"] == "hi"
    db.add_event("e1", sid, "agent.plan", {"plan": "x"})
    assert db.list_events(sid)[0]["data"]["plan"] == "x"
    db.close()


def test_db_self_heals_on_corruption(aos_home):
    path = Path(aos_home) / "corrupt.db"
    path.write_bytes(b"this is not a sqlite file at all")
    db = DB(str(path))
    db.create_session(new_session_id(), "t", "/tmp/ws")
    db.close()
    assert path.exists()
    quarantined = list(Path(aos_home).glob("corrupt.db.corrupt-*"))
    assert quarantined, "corrupt db should be quarantined, not deleted"
