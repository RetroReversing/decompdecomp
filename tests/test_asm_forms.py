"""The forms the inline assembly evidence reads that are more than one instruction (arch/asm_forms.py)."""
from types import SimpleNamespace

from decompnet import arch, asm_evidence
from decompnet.arch import asm_forms


def test_a_jump_with_two_nops_behind_it_is_a_form_of_its_own():
    """An N64 game's `lui $a0; jalr $a0; nop; nop` was assembly; each instruction alone is in any compiled function."""
    def code(*lines):
        out = []
        for i, line in enumerate(lines):
            name, _, operands = line.partition(" ")
            goes = (0,) if name.startswith("b") else ()
            out.append(asm_forms.Op(4 * i, 4, name, operands, line, goes))
        return out
    mips = arch.get("mips")
    target = code("addiu $sp, $sp, -0x18", "lui $a0, 0x8030", "jalr $a0", "nop", "nop", "jr $ra", "addiu $sp, $sp, 0x18")
    form = (asm_forms.NEVER_EMITTED, "jalr R; nop; nop")
    assert asm_evidence._common_forms(mips, target, [1, 2, 3, 4]) == {form} == asm_evidence._common_forms(mips, target, [2, 3, 4])
    # half of it, or anything else named with it, is judged by its own form
    assert form not in asm_evidence._common_forms(mips, target, [1, 2, 3])
    assert len(asm_evidence._common_forms(mips, target, [0, 1, 2, 3, 4])) == 2
    # one nop is what a compiler leaves, and a match in C that has the whole form proves it is emitted
    assert not asm_forms.unfilled_jumps(code("jalr $a0", "nop", "jr $ra", "nop"), mips.register_names)
    assert form in asm_evidence._occurs("mips", target) and form not in asm_evidence._occurs("mips", target[:4])
    assert not asm_evidence._unfilled(SimpleNamespace(ends_in_delay_branch=None, register_names=None), target)


def test_the_same_linked_word_is_the_same_instruction_however_it_is_named():
    """The original's `lui $a0, %hi(entrypoint)` and a literal address in the C link to the same bytes."""
    from decompnet import asm_evidence
    from decompnet.arch.asm_forms import Op

    def op(at, text, word, goes=()):
        return Op(at, 4, text.split()[0], '', text, goes, word=word)
    target = [op(0, 'lui $a0, %hi(entrypoint)', b'\x3c\x04\x80\x30'), op(4, 'cache 0x10, 0($a0)', b'c')]
    mine = [op(0, 'lui $a0, 0x8030', b'\x3c\x04\x80\x30')]
    assert asm_evidence.same_beside(target, mine, {1})
    assert asm_evidence.elsewhere(target, mine, {1}) == []
    assert not asm_evidence.same_beside(target, [op(0, 'lui $a0, 0x8040', b'\x3c\x04\x80\x40')], {1})
