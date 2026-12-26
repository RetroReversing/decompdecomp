"""A look-alike's switch with the arms that differ written from the target (app/twin_arms.py)."""
import io
import struct

from elftools.elf.elffile import ELFFile

from decompnet.app import twin_arms
from tests.test_twin_fit import ADDRESSES, CAR, HEAD, Net, fitted  # noqa: F401

X = ('param', 0)
ARMS = HEAD + CAR + '''s32 f(Car *car, s32 msg) {
    s32 got;
    switch (msg) {
%s    }
    return 0;
}
'''
SHARED = '''    case 7:
        got = car->id;
        if (got == car->mode) {
            got = car->hits + 1;
        }
        car->id = got;
        play(got);
        wait(car->mode);
        break;
'''


def test_an_expression_of_the_chosen_value_is_worked_out():
    minus = ('op', '+', X, ('int', 0xfffffffb))  # x - 5
    below = ('op', '<', ('cast', 'unsigned int', minus), ('int', 6))
    assert [twin_arms.known(below, X, n) for n in (4, 5, 10, 11)] == [0, 1, 1, 0]
    assert twin_arms.known(('op', '<', X, ('int', 3)), X, -1) == 1
    assert twin_arms.known(('op', '==', ('param', 1), ('int', 3)), X, 3) is None


def test_the_cases_of_a_switch_are_read_with_their_labels():
    code = 'switch (a) { case 1: case 0x2: f(); break; case 3: { g(b ? 1 : 2); } default: h(); }'
    [(_, _, groups)] = twin_arms.switches(code, 0, len(code))
    assert [g[0] for g in groups] == [[1, 2], [3], [None]] and code[groups[1][2]:groups[1][3]].strip() == '{ g(b ? 1 : 2); }'
    assert twin_arms.switches('switch (a) { case RED: f(); }', 0, 30) == []


def test_arms_that_are_other_code_are_written_from_the_target(fitted):  # noqa: F811
    donor = ARMS % ('    case 3:\n        play(1);\n        break;\n' + SHARED)
    truth = ARMS % ('    case 3:\n        stop(car->hits);\n        if (car->mode != 0) {\n            wait(car->mode);\n        }\n        D_B = 2;\n        break;\n' + SHARED)
    fit, body = fitted(donor, truth)
    assert body.exact and 'got = car->hits + 1;' in body.source, (fit.log, body.source)


def test_a_case_and_a_default_the_look_alike_lacks_are_added(fitted):  # noqa: F811
    donor = ARMS % ('    case 3:\n        play(1);\n        break;\n' + SHARED)
    truth = ARMS % ('    case 3:\n        play(1);\n        break;\n' + SHARED + '    case 9:\n        D_A = 4;\n        stop(5);\n        break;\n    default:\n        return 1;\n')
    fit, body = fitted(donor, truth)
    assert body.exact and 'case 9:' in body.source and 'return 1;' in body.source, (fit.log, body.source)


def test_a_jump_table_leads_to_its_arms(fitted, monkeypatch):  # noqa: F811
    calls = ''.join(f'    case {n}:\n        play({n * 3});\n        D_A = {n};\n        break;\n' for n in range(6))
    truth = ARMS % (calls + SHARED)
    seen = {}
    init = Net.__init__

    def made(self, root, source, name='f'):
        init(self, root, source, name)
        elf = ELFFile(io.BytesIO(self._compile(self.proj, '', source, self.fn).obj))
        rodata = elf.get_section_by_name('.rodata')
        seen['table'] = b''.join(struct.pack('>I', self.fn['vram'] + int.from_bytes(rodata.data()[k:k + 4], 'big')) for k in range(0, 32, 4))
    monkeypatch.setattr(Net, '__init__', made)
    monkeypatch.setattr(Net, 'reader', lambda self, proj, fn: lambda address, size: seen['table'][address:][:size] if address < 0x40 else b'\0' * size)
    fit, body = fitted(ARMS % (calls.replace('    case 4:\n        play(12);\n        D_A = 4;\n        break;\n', '') + SHARED), truth)
    assert 'play(12);' in body.source or 'play(0xC);' in body.source, (fit.log, body.source)


def test_a_call_with_arguments_on_the_stack_is_written_whole(fitted, monkeypatch):  # noqa: F811
    monkeypatch.setitem(ADDRESSES, 'text', 0x80002300)
    monkeypatch.setitem(ADDRESSES, 'note', 0x80002400)
    head = 'void text(s32, s32, s32, s32, s32, s32);\nvoid note(s32, ...);\n'
    donor = (ARMS % ('    case 3:\n        play(1);\n        break;\n' + SHARED)).replace('s32 f(', head + 's32 f(')
    truth = donor.replace('play(1);', 'text(1, 2, 3, 4, 5, car->hits);\n        note(4, 5, 6);')
    fit, body = fitted(donor, truth)
    assert body.exact and 'note(4, 5, 6);' in body.source, (fit.log, body.source)
