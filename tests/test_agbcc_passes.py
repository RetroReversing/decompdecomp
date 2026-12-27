"""agbcc's passes and preprocessed C (the match-function skill's passes.py and preprocess.py): its pack is a shell
command with no driver, so both failed on every GBA function."""
from pathlib import Path

import pytest

from decompnet import compiler, toolchains
from decompnet.app import compiler_diagnostics, compiler_passes
from decompnet.project import compiler_config

C = 'extern int g(int); int f(int a, int b) { int x = g(a); int y = g(b); return x * y + a; }'
AGBCC_LIKE = ['agbcc', 'old_agbcc', 'agbcc_arm', 'agbcc-2003', 'agbcc-fe8j', 'agbcc_arm_patched', 'gcc-arm-000512',
              'agbcp', 'egcs-gba-cpp']
needs_agbcc = pytest.mark.skipif(not (toolchains.installed('agbcc') and toolchains.installed('arm-gnu')),
                                 reason='needs agbcc')


@pytest.mark.parametrize('toolchain', AGBCC_LIKE)
def test_every_agbcc_like_pack_keeps_its_dumps_and_has_a_preprocessor_step(toolchain):
    pack = toolchains.get(toolchain)
    assert pack.pass_dumps and not pack.driver
    cpp, cc1 = compiler.shell_cpp(pack.cmd)
    assert cpp[:2] == ['/bin/sh', '-c'] and cpp[2].endswith('-o "$obj.i"') and ' && ' not in cpp[2]
    assert '$@' in cc1 and 'IN.i' in cc1 and cc1[cc1.index('-o') + 1] == 'OUT.s'


def test_driver_packs_are_not_split_as_shell_commands():
    assert compiler.shell_cpp(toolchains.get('camelot-gcc').cmd) is None
    assert compiler.shell_cpp(['gcc', '-c', '{src}', '-o', '{obj}']) is None


def test_a_local_pseudos_own_number_is_not_a_hard_register():
    """GCC 2.95 writes a conflicts line for every pseudo, local-alloc's too, with its own number in it."""
    greg = ';; 1 regs to allocate: 24\n;; 22 conflicts: 22 0 13\n;; 24 conflicts: 24 22 0 13\n'
    lines = compiler_passes.conflicts({'phases': {'greg': {'excerpt': greg}}})
    assert lines == ['pseudo 24 (temp) is live with hard regs 0 13']


def config(tmp_path, toolchain):
    return compiler_config(Path(tmp_path), {'compiler': {'toolchain': toolchain, 'flags': ['-mthumb-interwork', '-O2']}})


@needs_agbcc
@pytest.mark.parametrize('toolchain', ['agbcc', 'old_agbcc'])
def test_agbcc_is_preprocessed_and_dumped(tmp_path, toolchain):
    cfg = config(tmp_path, toolchain)
    if compiler._sandbox_mode(cfg) != 'none':
        pytest.skip('preprocessing needs an unsandboxed compile')
    pre = compiler.preprocess_candidate(cfg, 'typedef int s32;\n#define TWICE(x) ((x) * 2)\n', C.replace('+ a', '+ TWICE(a)'))
    assert 'error' not in pre, pre
    assert 'TWICE' not in pre['text'] and 'typedef int s32' in pre['text']
    assert pre['cc1'][0].endswith('/' + toolchain) and pre['cc1'][-3:] == ['IN.i', '-o', 'OUT.s'] and '-O2' in pre['cc1']
    result = compiler_diagnostics.diagnose({'toolchain': toolchain, 'flags': ['-mthumb-interwork', '-O2']}, '', C, 'f',
                                           root=tmp_path, excerpts=('greg',), keep_files=True)
    assert result.get('output_unchanged'), result
    assert result['allocation']['values'] and result['phases']['greg']['excerpt']
    # the preprocessed C and the assembly are kept too (passes.py --save): the compile's direct steps deleted them
    assert {'i', 's', 'lreg', 'greg'} <= set(result['files'])
