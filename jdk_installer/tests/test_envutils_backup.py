import json
import tempfile
from pathlib import Path

import jdk_installer.envutils as envutils


def test_backup_and_restore(monkeypatch, tmp_path: Path):
    # Mock read/write to avoid touching registry
    state = {"Path": r"C:\Old\Path", "JAVA_HOME": r"C:\Old\Java"}

    def fake_read(name: str):
        return state.get(name)

    writes = {}

    def fake_write(name: str, value: str):
        writes[name] = value

    monkeypatch.setattr(envutils, "read_machine_env", fake_read)
    monkeypatch.setattr(envutils, "write_machine_env", fake_write)

    profile = tmp_path / "profile.json"
    # call backup
    p = envutils.backup_machine_env(str(profile))
    assert Path(p).exists()
    data = json.loads(Path(p).read_text(encoding="utf-8"))
    assert data["Path"] == state["Path"]
    assert data["JAVA_HOME"] == state["JAVA_HOME"]

    # mutate writes and call restore
    result = envutils.restore_machine_env(str(profile))
    assert result
    # confirm that write_machine_env was called for Path and JAVA_HOME
    assert "Path" in writes and "JAVA_HOME" in writes
