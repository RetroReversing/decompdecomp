"""A branch with no other operand (`b`, `bc1f`, `jmp`) is labelled by the offset in its function it goes to.

#5692 labelled it by its distance from itself, which the scorer went on reading as an offset, while the gateway's judge
kept offsets: one candidate had two scores. The gateway's `mips_diff` tests have the same cases and numbers."""
import struct

import pytest

from decompnet import scoring
from decompnet.app import mcp_gateway
from decompnet.elfobj import FunctionObj, extract_function

# target, candidate, score. Instructions before the branch keep it off offset 0, where a distance and an offset
# are the same.
CASES = {
    # one instruction added inside the branch: it still goes to its counterpart's target
    "counterpart": ([0x24840001, 0x24840001, 0x10000003, 0x00000000, 0x24A50001, 0x24C60001, 0x03E00008, 0x00000000],
        [0x24840001, 0x24840001, 0x10000004, 0x00000000, 0x24A50001, 0x00851021, 0x24C60001, 0x03E00008, 0x00000000], 100),
    # one added before the branch and one inside, and it kept its distance: it goes one instruction short
    "same_distance": ([0x24840001, 0x10000003, 0x00000000, 0x24A50001, 0x24C60001, 0x03E00008, 0x00000000],
        [0x24840001, 0x00851023, 0x10000003, 0x00000000, 0x24A50001, 0x00851021, 0x24C60001, 0x03E00008, 0x00000000], 210),
    # a branch missing and another added, as long as it but to another place: not one that moved
    "unrelated": ([0x10000002, 0x24840001, 0x00851021, 0x00851023, 0x00851024],
        [0x24840001, 0x00851021, 0x00851023, 0x00851024, 0x10000002], 200),
    # one branch, to the same place, written later: a reorder
    "moved": ([0x10000004, 0x24840001, 0x00851021, 0x00851023, 0x00851024],
        [0x24840001, 0x00851021, 0x00851023, 0x00851024, 0x10000000], 60),
}


def objects(kind, big_endian):
    target, candidate, score = CASES[kind]
    pack = lambda ws: b"".join(struct.pack(">I" if big_endian else "<I", w) for w in ws)  # noqa: E731
    return FunctionObj("f", "mips", big_endian, pack(target)), FunctionObj("f", "mips", big_endian, pack(candidate)), score


@pytest.mark.parametrize("big_endian", (True, False))
@pytest.mark.parametrize("kind", CASES)
def test_a_lone_branch_is_scored_by_where_it_goes(kind, big_endian):
    target, candidate, score = objects(kind, big_endian)
    assert scoring._diff(target, candidate).score == score


@pytest.mark.parametrize("big_endian", (True, False))
@pytest.mark.parametrize("kind", CASES)
def test_both_scorers_of_the_gateway_agree(kind, big_endian, monkeypatch):
    """The judge's own comparison (mips_diff) and the one the other consoles use (similarity's instructions and
    scoring-diff), rows included."""
    program = mcp_gateway.built()
    if program is None:
        pytest.skip("no current gateway built")
    from decompnet.rom.desktop_judge import RustJudge
    target, candidate, score = objects(kind, big_endian)
    python = scoring._diff(target, candidate)
    judge = RustJudge(program)
    try:
        native = judge.diff(target, candidate)
    finally:
        judge.close()
    monkeypatch.setenv("DECOMP_MCP_GATEWAY", str(program))
    monkeypatch.setattr(scoring._decoders, "instructions", None, raising=False)
    other = scoring._diff(target, candidate)
    assert python.score == native.score == other.score == score
    assert python.rows == native.rows == other.rows


def section_object(functions):
    """A PowerPC ELF object with these functions, one after another, in one .text."""
    text, symbols, names = b"", [struct.pack(">IIIBBH", 0, 0, 0, 0, 0, 0)], b"\0"
    for name, code in functions:
        symbols.append(struct.pack(">IIIBBH", len(names), len(text), len(code), 0x12, 0, 1))
        names += name.encode() + b"\0"
        text += code
    table = b"\0.text\0.symtab\0.strtab\0.shstrtab\0"
    parts = [(b"", 0, 0, 0, 0), (text, 1, 6, 0, 0), (b"".join(symbols), 2, 0, 3, 1), (names, 3, 0, 0, 0), (table, 3, 0, 0, 0)]
    body, headers = b"", []
    for (data, kind, flags, link, info), name in zip(parts, (b"", b".text", b".symtab", b".strtab", b".shstrtab")):
        headers.append(struct.pack(">10I", table.index(name + b"\0"), kind, flags, 0, 52 + len(body), len(data), link, info,
                                   4, 16 if kind == 2 else 0))
        body += data + b"\0" * (-len(data) % 4)
    head = b"\x7fELF\x01\x02\x01" + b"\0" * 9 + struct.pack(">HHIIIIIHHHHHH", 1, 20, 1, 0, 0, 52 + len(body), 0, 52, 0, 0, 40, 5, 4)
    return head + body + b"".join(headers)


def test_where_an_object_keeps_the_function_does_not_show():
    """#5692's case: the same code at two offsets (a delinked target keeps each function in its own section, a compiled
    object may keep them together) reads the same, branches included."""
    code = struct.pack(">6I", 0x419A0014, 0x48000010, 0x60000000, 0x4BFFFFF4, 0x60000000, 0x4E800020)
    alone = extract_function(section_object([("f", code)]), "f")
    behind = extract_function(section_object([("g", struct.pack(">I", 0x60000000) * 0x124), ("f", code)]), "f")
    d = scoring._diff(alone, behind)
    assert d.bytes_match and d.score == 0 and all(m == " " and a == b for m, a, b in d.rows)
    assert [i.text for i in scoring.disassemble(behind)][1:4] == ["b .L14", "nop", "b .L0"]


def test_an_older_gateway_does_not_label_the_instructions(monkeypatch):
    from decompnet import rust_similarity
    monkeypatch.setattr(rust_similarity, "_gateway_exe", lambda: "gateway")
    for text, reads in (("add_mips_batch, disassemble_batch", False), ("add_mips_batch, disassemble_batch offset_labels", True)):
        monkeypatch.setattr(rust_similarity, "_help", lambda exe, text=text: text)
        assert rust_similarity.available() and rust_similarity.disassembles() is reads
