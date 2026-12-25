"""Tests don't run against a gateway built from older sources (tests/conftest.py)."""
import os

from decompnet.app import mcp_gateway
from tests import conftest


def test_a_build_older_than_the_sources_counts_as_not_built(tmp_path, monkeypatch):
    source, program = tmp_path / 'src' / 'main.rs', tmp_path / 'gateway'
    source.parent.mkdir()
    source.write_text('')
    program.write_text('')
    os.utime(source, ns=(2_000, 2_000))
    monkeypatch.setattr(mcp_gateway, 'built', lambda: program)
    monkeypatch.setattr(conftest, '_stale_gateway', [])  # (not this run's)
    conftest.ignore_stale_gateway(tmp_path)
    os.utime(program, ns=(3_000, 3_000))
    assert mcp_gateway.built() == program
    os.utime(program, ns=(1_000, 1_000))
    assert mcp_gateway.built() is None
