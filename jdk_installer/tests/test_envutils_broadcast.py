import ctypes
from unittest import mock

import jdk_installer.envutils as envutils


def test_broadcast_env_change_called(monkeypatch):
    # Mock ctypes.windll.user32.SendMessageTimeoutW
    fake_user32 = mock.MagicMock()
    fake_smto = mock.MagicMock(return_value=1)
    fake_user32.SendMessageTimeoutW = fake_smto
    monkeypatch.setattr(ctypes, 'windll', mock.MagicMock(user32=fake_user32))

    ok = envutils.broadcast_env_change()
    assert ok is True
    assert fake_smto.called
