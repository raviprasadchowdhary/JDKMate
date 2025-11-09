import ctypes
from unittest import mock

import jdk_installer.msi as msi_mod


def test_enumerate_installed_products_mock(monkeypatch):
    # Create fake msi APIs
    fake_msi = mock.MagicMock()

    # MsiEnumProductsW will return 0 for first, non-zero to stop thereafter
    def enum_products(idx, buf):
        if idx == 0:
            # write a fake GUID
            val = "{FAKE-PROD-CODE-0000-0000-000000000000}"
            buf.value = val
            return 0
        return 1601  # ERROR_NO_MORE_ITEMS

    def get_product_info(prodcode, prop, buf, size_ptr):
        s = {
            "ProductName": "Eclipse Temurin JDK",
            "InstallLocation": "C:\\Program Files\\Eclipse Adoptium\\jdk-25",
            "VersionString": "25.0.1",
            "UninstallString": "msiexec /x {FAKE-PROD-CODE} /qn",
        }.get(prop, None)
        if s is None:
            return 1605  # ERROR_UNKNOWN_PRODUCT
        # write to buffer
        buf.value = s
        size_ptr.contents.value = (len(s) + 1) * 2
        return 0

    fake_msi.MsiEnumProductsW = enum_products
    fake_msi.MsiGetProductInfoW = get_product_info
    monkeypatch.setattr(ctypes, "windll", mock.MagicMock(msi=fake_msi))

    prods = msi_mod.enumerate_installed_products()
    assert isinstance(prods, list)
    assert len(prods) == 1
    assert prods[0]["ProductName"] == "Eclipse Temurin JDK"


def test_uninstall_product_by_code_dry(monkeypatch, tmp_path):
    # Mock subprocess.run to simulate a successful uninstall
    fake_proc = mock.MagicMock(returncode=0, stdout="ok", stderr="")
    monkeypatch.setattr(msi_mod.subprocess, "run", lambda *a, **k: fake_proc)
    rc, out, err = msi_mod.uninstall_product_by_code("{FAKE-PROD}")
    assert rc == 0
    assert out == "ok"
