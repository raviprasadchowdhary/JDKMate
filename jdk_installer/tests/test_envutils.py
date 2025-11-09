import os
import sys
import tempfile
from jdk_installer import envutils


def test_split_and_join():
    p = os.pathsep.join([r"C:\Java\bin", r"C:\Windows\System32"])
    parts = envutils.split_path_entries(p)
    assert any("Java" in x for x in parts)
    joined = envutils.join_path_entries(parts)
    assert joined == p


def test_normalize():
    p = r"C:\Some\Path\\"
    n = envutils.split_path_entries(p)
    assert n[0].endswith("Path")
