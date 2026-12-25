"""IDO 4.1's programs translated to C (consoles/n64/ecoff_recomp), on a homemade IRIX 4 program."""
import shutil
import struct
import subprocess
import sys
from importlib import resources

import pytest

from decompnet.consoles.n64 import ecoff_recomp

TEXT, DATA = 0x400200, 0x10000000


def ecoff(words, data, entry=TEXT):
    text = struct.pack(f'>{len(words)}I', *words)
    sections = [(b'.text', TEXT, text), (b'.data', DATA, data), (b'.comment', 0, b'xxxx')]
    offset = 20 + 56 + 40 * len(sections)
    headers = b''
    for name, address, body in sections:
        headers += name.ljust(8, b'\0') + struct.pack('>6I2HI', address, address, len(body), offset, 0, 0, 0, 0, 0)
        offset += len(body)
    optional = struct.pack('>2H4I', 0x10b, 0, 0, 0, 0, entry).ljust(56, b'\0')
    return (struct.pack('>2H3I2H', 0x160, len(sections), 0, 0, 0, len(optional), 2) + optional + headers
            + b''.join(body for *_, body in sections))


def i(op, rs, rt, imm):
    return op << 26 | rs << 21 | rt << 16 | imm & 0xffff


def s(fn, rs=0, rt=0, rd=0):
    return rs << 21 | rt << 16 | rd << 11 | fn


def jal(address):
    return 3 << 26 | address >> 2


FACT, CASES = TEXT + 0x40, TEXT + 0x80
PROGRAM = [  # instructions made by i (immediate) and s (register)
    jal(FACT), i(9, 0, 4, 5),               # fact(5), its argument set in the delay slot
    i(15, 0, 8, DATA >> 16),                # lui $t0
    i(35, 8, 9, 4),                         # lw $t1, 4($t0): the jump table's second entry
    s(8, 9), i(9, 2, 16, 0),                # jr $t1; $s0 = 120 in the delay slot
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    # FACT: recursive, so a call must come back to its own stack frame
    i(7, 4, 0, 4), i(9, 29, 29, -24),       # bgtz $a0, past the leaf; its stack frame in the delay slot
    i(9, 29, 29, 24), s(8, 31), i(9, 0, 2, 1),  # the leaf: return 1
    i(43, 29, 31, 20), i(43, 29, 4, 16),    # sw $ra; sw $a0
    jal(FACT), i(9, 4, 4, -1),
    i(35, 29, 4, 16), s(25, 4, 2), s(18, rd=2),  # lw $a0; multu; mflo $v0
    i(35, 29, 31, 20), s(8, 31), i(9, 29, 29, 24), 0,
    # CASES: the first is never taken
    i(9, 0, 16, 1), 0,
    i(34, 8, 10, 9), i(38, 8, 10, 12),      # lwl/lwr $t2, an unaligned word: 0x00000003
    s(33, 16, 10, 4), i(9, 0, 2, 1001), 12,  # exit($s0 + $t2)
]


def test_a_program_becomes_pieces_entered_by_address(tmp_path):
    data = struct.pack('>2I', CASES, CASES + 8) + b'\xff\0\0\0\x03\xff\xff\xff'
    (tmp_path / 'program').write_bytes(ecoff(PROGRAM, data))
    files = ecoff_recomp.write_sources(tmp_path / 'program', None, tmp_path / 'c')
    text = ''.join(f.read_text() for f in files)
    assert f'uint32_t f_{FACT:x}(' in text and f'case {CASES + 8:#x}: goto L{CASES + 8:x};' in text
    assert 'unknown(' not in text
    if sys.platform != 'darwin' or not shutil.which('cc'):
        pytest.skip('the runtime is for macOS')
    here = resources.files('decompnet').joinpath('consoles', 'n64', 'ecoff_recomp')
    for name in ('runtime.h', 'runtime.c'):
        (tmp_path / name).write_bytes(here.joinpath(name).read_bytes())
    subprocess.run(['cc', '-O1', '-w', f'-I{tmp_path}', f'-DIMAGE="{tmp_path}/c/image.bin"', *map(str, files),
                    str(tmp_path / 'runtime.c'), '-o', str(tmp_path / 'run')], check=True, timeout=60)
    assert subprocess.run([tmp_path / 'run'], timeout=10).returncode == 123  # 5! + 3


def test_what_it_cannot_translate_is_said():
    with pytest.raises(ValueError, match='ECOFF'):
        ecoff_recomp.Program(b'\x7fELF' + bytes(60))
    assert ecoff_recomp.plain(0x40026000) is None  # mfc0: no program has it, and it would stop at `unknown`
    text = ''.join(ecoff_recomp.translate(ecoff_recomp.Program(ecoff([0x40026000, 0x03e00008, 0], b'\0' * 8)), 1))
    assert f'unknown({TEXT:#x}u);' in text
