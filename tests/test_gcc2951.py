"""The GCC 2.95.1 pack (Battle for Naboo): its registry entries and driver. No compiler or game is needed."""
import stat
import sys

import pytest

from decompnet import consoles, toolchains
from decompnet.consoles.n64 import gcc2951

WRAPPER = '''
PROFILES = {}
GCC2951_W32_CC1 = GAS = None

def compile_c_with_profile(source, output, profile, include_dirs=(), preproc_i_path=None):
    open(output, 'w').write(repr((GCC2951_W32_CC1, GAS, PROFILES[profile], open(preproc_i_path).read())))
    return 'bad' not in open(source).read(), 'cc1 said no'
'''


def tools(tmp_path):
    cpp = tmp_path / 'cpp'
    cpp.write_text(f'#!{sys.executable}\nimport shutil, sys\nshutil.copy(sys.argv[-2], sys.argv[-1])\n')
    cpp.chmod(cpp.stat().st_mode | stat.S_IEXEC)
    for name in ('cc1', 'as'):
        (tmp_path / name).write_text('')
    (tmp_path / 'wrapper.py').write_text(WRAPPER)
    return [tmp_path / n for n in ('cc1', 'cpp', 'as', 'wrapper.py')]


@pytest.mark.skipif(sys.platform == 'win32', reason='the stub preprocessor is a script')
def test_driver_gives_the_wrapper_our_tools_and_flags(tmp_path):
    source, output = tmp_path / 'f.c', tmp_path / 'f.o'
    source.write_text('int f(void) { return 1; }')
    gcc2951.compile_source(*tools(tmp_path), source, output, tmp_path, ['-O2', '-mcpu=4300', '-DX=1'])
    cc1, gas, profile, preprocessed = eval(output.read_text())
    assert cc1.endswith('cc1') and gas.endswith('as')
    assert profile['cc_flags'] == ['-O2', '-mcpu=4300'] and profile['asn64'] and profile['cop1_nop']
    assert preprocessed == source.read_text()
    source.write_text('bad')
    with pytest.raises(ValueError, match='cc1 said no'):
        gcc2951.compile_source(*tools(tmp_path), source, output, tmp_path, [])


def test_pack_is_registered_and_pinned():
    pack = toolchains.get('gcc-2.95.1-n64')
    assert set(pack.requires) == {'bfn-asn64-wrapper', 'binutils-mips'}
    compiler = next(c for c in consoles.get('n64').compilers if c.id == 'gcc-2.95.1-n64')
    assert not compiler.automatic  # one game's compiler: never surveyed on every N64 project
