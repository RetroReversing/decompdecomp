"""Unmatched functions written as `NONMATCH("...inc", decl) { draft } END_NONMATCH` (pret/SAT-R projects): a
submitted match replaces the whole wrapper, and the draft is read as plain C (a GBA game with about 190 of them
had every submission appended as a second definition)."""

from pathlib import Path

import pytest

from decompnet.app.forkengine import ForkEngine
from decompnet.forks import csource

WRAPPED = '''#include "global.h"

int before(void) { return 1; }

// draws it
NONMATCH("asm/non_matching/game/a__sub_1000.inc", void sub_1000(int *p))
{
    if (*p) {
        *p = 0;
    }
}
END_NONMATCH

int after(void) { return 2; }
'''

SPLIT = '''#if (GAME == 1)
NONMATCH("asm/non_matching/game/c__sa2__sub_2000.inc",
         u32 SA2_LABEL(sub_2000)(int a))
#else
u32 SA2_LABEL(sub_2000)(int a)
#endif
{
    return a;
}
END_NONMATCH

int after(void) { return 2; }
'''

SPLIT_ELSE = '''#if (GAME == 2)
void Task(void)
#else
NONMATCH("asm/non_matching/game/m__Task.inc",
         void Task(void))
#endif
{
    before();
}
END_NONMATCH
'''

PLAIN = "void sub_1000(int *p)\n{\n    *p = 0;\n}\n"


def test_find_covers_the_whole_wrapper_and_get_reads_the_draft_as_c():
    start, end = csource.find(WRAPPED, "sub_1000")
    assert WRAPPED[start:end].startswith('NONMATCH(') and WRAPPED[start:end].endswith("END_NONMATCH\n")
    code = csource.get(WRAPPED, "sub_1000")
    assert code.startswith("void sub_1000(int *p)\n{") and code.endswith("    }\n}\n")
    assert "NONMATCH" not in code
    # the offsets and lines of what was found stay, for those that slice it
    same = csource.definition(WRAPPED, (start, end))
    assert len(same) == end - start and same.count("\n") == WRAPPED[start:end].count("\n")


def test_replace_puts_plain_c_where_the_wrapper_was():
    out = csource.replace(WRAPPED, "sub_1000", PLAIN)
    assert "NONMATCH" not in out and out.count("sub_1000(int *p)") == 1
    assert "// draws it\n" + PLAIN in out
    assert out.index("before") < out.index("sub_1000(int") < out.index("int after")
    # an agent that sends the wrapper back gets plain C written, never the assembly include
    again = csource.replace(WRAPPED, "sub_1000", WRAPPED[slice(*csource.find(WRAPPED, "sub_1000"))])
    assert "NONMATCH" not in again and "asm/non_matching" not in again


def test_an_empty_draft_and_neighbours_keep_their_own_bounds():
    text = ('NONMATCH("asm/a.inc", void a(void)) { }\nEND_NONMATCH\n\n'
            'NONMATCH("asm/b.inc", void b(void)) { }\nEND_NONMATCH\n')
    assert csource.get(text, "a").split() == "void a(void) { }".split()
    out = csource.replace(text, "b", "void b(void) { a(); }")
    assert out.startswith('NONMATCH("asm/a.inc", void a(void)) { }\nEND_NONMATCH\n') and out.endswith("void b(void) { a(); }\n")
    assert csource.find(text, "c") is None


@pytest.mark.parametrize("name", ["sa2__sub_2000", "sub_2000"])
def test_a_header_split_between_if_branches_is_replaced_whole(name):
    assert csource.find(SPLIT, name) == (0, SPLIT.index("\nint after"))
    code = csource.get(SPLIT, name)
    assert "#" not in code and code.count("SA2_LABEL(sub_2000)") == 1 and code.endswith("return a;\n}\n")
    out = csource.replace(SPLIT, name, "u32 sa2__sub_2000(int a)\n{\n    return a + 0;\n}")
    assert "#" not in out and "NONMATCH" not in out and out.endswith("}\n\nint after(void) { return 2; }\n")
    # the plain definition is found again, however its name is spelled
    spelled = csource.replace(SPLIT, name, "u32 SA2_LABEL(sub_2000)(int a)\n{\n    return a;\n}")
    assert csource.get(spelled, name).startswith("u32 SA2_LABEL(sub_2000)")


def test_the_wrapper_in_the_else_branch():
    assert csource.find(SPLIT_ELSE, "Task") == (0, len(SPLIT_ELSE))
    code = csource.get(SPLIT_ELSE, "Task")
    assert "#" not in code and code.count("void Task(void)") == 1
    assert csource.replace(SPLIT_ELSE, "Task", "void Task(void) {}") == "void Task(void) {}\n"


def test_an_end_of_wrapper_inside_its_own_if_is_taken_with_it():
    text = ('#if (GAME == 1)\nNONMATCH("asm/a.inc", void a(void))\n#else\nvoid a(void)\n#endif\n{\n    b();\n'
            '#if (GAME == 1)\n}\n#if (GAME == 1)\nEND_NONMATCH\n#endif\n#endif\nint keep;\n')
    code = csource.get(text, "a")
    assert "#else" not in code and "NONMATCH" not in code
    assert csource.replace(text, "a", "void a(void) {}") == "void a(void) {}\nint keep;\n"
    ended = 'NONMATCH("asm/a.inc", void a(void)) {\n}\n#if 1\nEND_NONMATCH\n#endif\nint keep;\n'
    assert csource.get(ended, "a").split() == "void a(void) { }".split()
    assert csource.replace(ended, "a", "void a(void) {}") == "void a(void) {}\nint keep;\n"


def test_an_if_that_also_holds_declarations_stays_and_is_closed_first():
    text = ('#if (GAME == 1)\nextern int x;\nNONMATCH("asm/a.inc", void a(void))\n#else\nvoid a(void)\n#endif\n'
            '{\n    b();\n}\n#if (GAME == 1)\nEND_NONMATCH\n#endif\nint keep;\n')
    assert csource.get(text, "a").split() == "void a(void) { b(); }".split()
    assert csource.replace(text, "a", "void a(void) {}") == (
        "#if (GAME == 1)\nextern int x;\n#endif\nvoid a(void) {}\nint keep;\n")


def test_the_fork_engine_places_a_match_over_the_wrapper(tmp_path: Path):
    """The path compile_and_diff writes a try through (ForkEngine._place)."""
    (tmp_path / "src").mkdir()
    path = tmp_path / "src" / "a.c"
    path.write_text(WRAPPED)

    class Project:
        root = tmp_path

        def safe_path(self, rel, write=False):
            return tmp_path / rel

    class Unit:
        name, source = "src/a", "src/a.c"

    engine = ForkEngine.__new__(ForkEngine)
    engine._hidden = lambda *args: None
    code, after, where, before = engine._place({}, Project(), Unit(), {}, PLAIN, ["sub_1000"])
    assert where == path and before == WRAPPED and code == PLAIN
    assert after == WRAPPED.replace(WRAPPED[slice(*csource.find(WRAPPED, "sub_1000"))], PLAIN)
    # what a brief shows of the file as it is
    assert ForkEngine._names({"symbol": "sub_1000"}, {"name": "sub_1000"}) == ["sub_1000", "sub_1000::~sub_1000"]
    assert csource.plain(before, csource.find(before, "sub_1000")).startswith("void sub_1000(int *p)")
