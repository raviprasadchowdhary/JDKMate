import platform
import ctypes
from unittest import mock

from jdk_installer import installer_core


def test_detect_arch_overrides(monkeypatch):
    assert installer_core.detect_arch('x64') == 'x64'
    assert installer_core.detect_arch('arm64') == 'arm64'


def test_detect_arch_from_platform(monkeypatch):
    monkeypatch.setattr(platform, 'machine', lambda: 'AMD64')
    assert installer_core.detect_arch(None) == 'x64'
    monkeypatch.setattr(platform, 'machine', lambda: 'ARM64')
    assert installer_core.detect_arch(None) == 'arm64'


def test_is_admin(monkeypatch):
    class FakeShell:
        def IsUserAnAdmin(self):
            return True

    monkeypatch.setattr(ctypes, 'windll', mock.MagicMock(shell32=FakeShell()))
    assert installer_core.is_admin()
