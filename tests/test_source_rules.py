"""Submitted C can't read a file outside its compile folder: the include rules (decompnet/source_rules.py), which
the gateway mirrors from the same cases."""
import json
import subprocess
from pathlib import Path

import pytest

from decompnet import compiler, seatbelt, source_rules

CASES = json.loads((Path(__file__).parent / "fixtures" / "source_rules.json").read_text())


@pytest.mark.parametrize("name", CASES["refused"])
def test_refused(name):
    with pytest.raises(compiler.SourceRejected):
        compiler.check_source(CASES["refused"][name])


@pytest.mark.parametrize("name", CASES["accepted"])
def test_accepted(name):
    compiler.check_source(CASES["accepted"][name])


def test_the_shared_header_may_name_system_headers_but_not_outside_files():
    compiler.check_source("int f;", context="#include <math.h>\n")
    with pytest.raises(compiler.SourceRejected, match="shared header"):
        compiler.check_source("int f;", context='#define H "/etc/passwd"\n#include H\n')


def test_a_projects_own_source_may_go_up_inside_the_project():
    assert not source_rules.problems('#include "../include/a.h"\n', angled=True, folder="src")
    assert source_rules.problems('#include "../../a.h"\n', angled=True, folder="src")
    assert source_rules.problems('#include "/a.h"\n', angled=True, folder="src")


@pytest.mark.skipif(not seatbelt.available(), reason="macOS's sandbox isn't available")
def test_the_macos_sandbox_reads_the_compile_folder_and_not_beside_it(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    (work / "in.h").write_text("inside")
    (tmp_path / "out.h").write_text("outside")

    def cat(path):
        return subprocess.run(seatbelt.wrap(["/bin/cat", str(path)], work, ()), capture_output=True, text=True,
                              timeout=30)

    assert cat(work / "in.h").stdout == "inside"
    blocked = cat(tmp_path / "out.h")
    assert blocked.returncode and "outside" not in blocked.stdout
    wrote = subprocess.run(seatbelt.wrap(["/usr/bin/touch", str(tmp_path / "new")], work, ()), capture_output=True,
                           timeout=30)
    assert wrote.returncode and not (tmp_path / "new").exists()
