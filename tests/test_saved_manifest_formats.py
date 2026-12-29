"""A published save opens again whatever format app/saves.py wrote it in."""
import json

import pytest

from decompnet.app import saves
from decompnet.forks.project import ForkProject


@pytest.mark.parametrize("fmt", saves.FORMATS)
def test_progress_save_reads_every_save_format(tmp_path, fmt):
    folder = tmp_path / "progress"
    folder.mkdir()
    manifest = {"format": fmt, "game": {"sha1": "a" * 40}}
    (folder / saves.MANIFEST).write_text(json.dumps(manifest))
    assert ForkProject(tmp_path, create_state=False).progress_save() == (folder, manifest)
