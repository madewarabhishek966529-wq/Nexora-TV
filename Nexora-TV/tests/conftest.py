import os
import shutil
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


@pytest.fixture()
def db():
    """Load the fixture channel database into the global lookup tables."""
    from zapline import api

    return api.load_data(os.path.join(FIXTURES, "data"))


@pytest.fixture()
def project(tmp_path, db, monkeypatch):
    """A scratch project directory with fixture playlists, wired into the commands module."""
    from zapline import commands, constants

    monkeypatch.setattr(constants, "DATA_DIR", os.path.join(FIXTURES, "data"))
    shutil.copytree(os.path.join(FIXTURES, "streams"), tmp_path / "streams")
    for name in ("STREAMS_DIR", "PUBLIC_DIR", "LOGS_DIR", "API_DIR", "README_DIR"):
        monkeypatch.setattr(commands, name, str(tmp_path / {"STREAMS_DIR": "streams", "PUBLIC_DIR": "dist",
                                                              "LOGS_DIR": "logs", "API_DIR": "api",
                                                              "README_DIR": "readme"}[name]))
    monkeypatch.setattr(commands, "ROOT_DIR", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    return tmp_path


def read(path):
    """Read a file without newline translation so CRLF line endings stay visible."""
    with open(path, encoding="utf8", newline="") as fh:
        return fh.read()
