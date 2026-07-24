from __future__ import annotations

import json
from pathlib import Path

import pytest

from groupclose.generate import generate
from groupclose.runner import build


@pytest.fixture(scope="session")
def base_dir(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("base")
    generate(out, seed=7, scenario="base")
    return out


@pytest.fixture(scope="session")
def unmapped_dir(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("unmapped")
    generate(out, seed=7, scenario="unmapped")
    return out


@pytest.fixture(scope="session")
def truth(base_dir) -> dict:
    return json.loads((base_dir / "truth.json").read_text())


@pytest.fixture(scope="session")
def con(base_dir):
    return build(base_dir)


def rows(connection, sql: str, params: list | None = None) -> list[tuple]:
    return connection.execute(sql, params or []).fetchall()
