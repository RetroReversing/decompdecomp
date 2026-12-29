"""Mermaid diagrams in Docs pages: the library is the one we checked, its frame is locked up, links stay links."""

import base64
import hashlib
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from decompnet.app import docs_markdown, docs_writer, written_docs

STATIC = Path(docs_writer.__file__).with_name("static")
NODE = shutil.which("node")
PAGE = "Runs [[updateRacer]].\n\n```mermaid\nflowchart TD\n  a[[loader]] --> b[\"Draw\"]\n```\n\nThen [[page:audio]] and [[drawRacer]]."


def test_the_library_is_the_published_one():
    folder = STATIC / "vendor/mermaid"
    digest = base64.b64encode(hashlib.sha256((folder / "mermaid.min.js").read_bytes()).digest()).decode()
    assert digest == "v4VTMtkJyKXsmUwXPgEhEN6gCf8fxdVizXNqdtSXG8U="
    assert digest in (folder / "README.md").read_text() and "MIT License" in (folder / "LICENSE").read_text()


def test_the_frame_reaches_nothing():
    policy = re.search(r'Content-Security-Policy" content="([^"]+)"', (STATIC / "diagram.html").read_text())[1]
    assert "default-src 'none'" in policy and "connect-src" not in policy and "img-src" not in policy
    page = (STATIC / "js/diagrams.js").read_text()
    assert 'setAttribute("sandbox", "allow-scripts")' in page  # allow-same-origin would hand it the app
    assert 'securityLevel: "strict"' in (STATIC / "js/diagram-frame.js").read_text()
    for name in re.findall(r'<script src="([^"]+)"', (STATIC / "diagram.html").read_text()):
        assert (STATIC / name).is_file()
    assert "mermaid.min.js" not in (STATIC / "index.html").read_text()  # 2.7 MB, only for a page with a diagram


def test_a_box_in_a_diagram_is_no_link():
    assert written_docs.links(PAGE) == (["updateRacer", "drawRacer"], ["audio"])
    assert written_docs.links("```MERMAID\nflowchart TD\n  a[[x]]") == ([], [])
    assert written_docs.links("```c\nint a;\n```\n[[main]]") == (["main"], [])


def test_a_diagram_goes_to_the_repository_as_written():
    saved = docs_markdown.linked(PAGE, lambda name: (name, "src/a.c"))
    assert "a[[loader]] --> b" in saved and docs_markdown.unlinked(saved) == PAGE


def test_the_writer_is_told_to_draw():
    text = docs_writer.PROMPT.format(title="G", count=8, draft=docs_writer.DRAFT, diagrams=docs_writer.DIAGRAMS, lists="all")
    assert "```mermaid" in text and "stateDiagram-v2" in text and "in quotes" in text


@pytest.mark.skipif(not NODE, reason="needs Node")
def test_the_page_draws_them():
    done = subprocess.run([NODE, str(Path(__file__).with_name("gui_diagrams.js"))], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
