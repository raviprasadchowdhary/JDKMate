import os
import shutil
from unittest import mock

import jdk_installer.validator as validator


def test_run_java_version_no_java(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda *a, **k: None)
    assert validator.run_java_version() is None


def test_compile_and_run_hello_no_javac(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda *a, **k: None)
    assert not validator.compile_and_run_hello(r"C:\fake\bin")
