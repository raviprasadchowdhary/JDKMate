import shutil
from unittest import mock

import jdk_installer.winget as winget


def test_has_winget(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda x: "C:\\Windows\\System32\\winget.exe" if x == "winget" else None)
    assert winget.has_winget()


def test_winget_version_no_winget(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda x: None)
    ok, ver = winget.winget_version()
    assert ok is False
