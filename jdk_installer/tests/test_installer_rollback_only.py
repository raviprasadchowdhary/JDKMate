import jdk_installer.installer_core as core


def test_rollback_only_skips_uninstall(monkeypatch):
    inst = core.Installer()
    # mock restore
    monkeypatch.setattr(core.envutils, "restore_machine_env", lambda p: True)
    # mock msi uninstall to raise if called
    monkeypatch.setattr(core.msi, "find_installed_products_by_name", lambda name: [{"ProductCode": "{FAKE}", "ProductName": "Eclipse Temurin"}])
    called = {"uninstalled": False}

    def fake_uninstall(code):
        called["uninstalled"] = True
        return 0, "ok", ""

    monkeypatch.setattr(core.msi, "uninstall_product_by_code", fake_uninstall)
    inst.rollback(None, uninstall=False)
    assert called["uninstalled"] is False
