import pytest
from unittest import mock

import jdk_installer.installer_core as core


def test_rollback_uses_msi_uninstall(monkeypatch):
    inst = core.Installer()
    # mock envutils.restore_machine_env
    monkeypatch.setattr(core.envutils, "restore_machine_env", lambda p: True)
    # mock msi.find_installed_products_by_name to return a fake product
    fake_prod = {"ProductCode": "{FAKE-PROD-CODE}", "ProductName": "Eclipse Temurin JDK"}
    monkeypatch.setattr(core.msi, "find_installed_products_by_name", lambda name: [fake_prod])
    # mock uninstall_product_by_code
    called = {}

    def fake_uninstall(code):
        called['code'] = code
        return 0, "ok", ""

    monkeypatch.setattr(core.msi, "uninstall_product_by_code", fake_uninstall)

    # run rollback
    inst.dry_run = False
    inst.rollback(None)
    assert called.get('code') == fake_prod["ProductCode"]


def test_rollback_dry_run_does_not_uninstall(monkeypatch):
    inst = core.Installer()
    monkeypatch.setattr(core.envutils, "restore_machine_env", lambda p: True)
    fake_prod = {"ProductCode": "{FAKE-PROD-CODE}", "ProductName": "Eclipse Temurin JDK"}
    monkeypatch.setattr(core.msi, "find_installed_products_by_name", lambda name: [fake_prod])
    called = {}

    def fake_uninstall(code):
        called['code'] = code
        return 0, "ok", ""

    monkeypatch.setattr(core.msi, "uninstall_product_by_code", fake_uninstall)
    inst.dry_run = True
    inst.rollback(None)
    assert called.get('code') is None
