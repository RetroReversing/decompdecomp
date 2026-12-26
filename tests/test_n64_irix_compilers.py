"""Additional N64 comparison profiles preserve host and byte-order boundaries."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from decompnet import consoles, linuxvm, toolchains
from decompnet.app.engine.compilers import CompilerMixin
from decompnet.compiler import compile_source
from decompnet.consoles.n64 import N64
from decompnet.consoles.n64.irix import compile_irix, convert_ecoff
from decompnet.elfobj import extract_function
from decompnet.project import compiler_config
from decompnet.rom.match import RomTarget, link
from decompnet.rom.symbols import Symbol, SymbolTable

SGI = ['ido-4.1', 'ido-5.2', 'ido-5.3-cxx', 'ido-5.3-tables4', 'ido-6.0', 'ido-6.0-tables4', 'mipspro-7.4.4']
GNU = ['gcc-egcs-1.1.2-4', 'gcc-4.4.0-n64']
MAC_NATIVE = SGI + GNU  # built on a Mac from source: no Linux VM


@pytest.mark.parametrize('tid', SGI + GNU)
def test_comparison_profiles_have_pins_host_limits_and_matching_guides(tid, monkeypatch):
    tc = toolchains.get(tid)
    assert tid in [c.id for c in N64.compilers]
    mac_native = tid in MAC_NATIVE
    assert tc.parts_for('linux-x86_64') and bool(tc.parts_for('macos-arm64')) == mac_native
    assert all(len(p['sha256']) == 64 for p in tc.parts)
    assert tc.family == ('ido' if tid in SGI else 'gcc')
    assert N64.m2c_target(tid) == ('mips-ido' if tid in SGI else 'mips-gcc')
    assert N64.up_front_guide(tid)
    # Host simulation must isolate WSL too: on Windows the real wanted() is otherwise true.
    monkeypatch.setattr(toolchains.wsl, 'wanted', lambda: False)
    monkeypatch.setattr(toolchains, 'current_platform', lambda: 'macos-arm64')
    monkeypatch.setattr(linuxvm, "wanted", lambda: True)
    monkeypatch.setattr(toolchains.wsl, 'wanted', lambda: False)
    assert tc.supported and tc.via_vm != mac_native
    monkeypatch.setattr(toolchains, 'current_platform', lambda: 'windows-x86_64')
    monkeypatch.setattr(toolchains.wsl, 'wanted', lambda: True)
    assert tc.via_wsl


@pytest.mark.parametrize('tid', SGI)
def test_sgi_packs_require_explicit_license_acceptance(tid, tmp_path, monkeypatch):
    monkeypatch.setenv('DECOMPNET_TOOLCHAINS', str(tmp_path))
    monkeypatch.setattr(toolchains, 'current_platform', lambda: 'linux-x86_64')
    with pytest.raises(toolchains.ToolchainError, match='accept-license'):
        toolchains.install(tid, log=lambda *_: None)
    assert not (tmp_path / tid).exists()


def test_experimental_profiles_are_not_added_to_routine_comparisons(monkeypatch):
    cfg = {'platform': 'n64', 'compiler': {'toolchain': 'gcc-2.7.2-kmc', 'flags': ['-O2']}}
    net = SimpleNamespace(cfg=lambda _: cfg, debug_flag_variants=lambda _, flags: [flags],
                          flag_variants=lambda _, flags: [flags])
    monkeypatch.setattr(toolchains, 'installed', lambda _: True)
    monkeypatch.setattr(toolchains, 'runtime_error', lambda _: None)
    monkeypatch.setattr(toolchains, 'current_platform', lambda: 'linux-x86_64')
    ids = {tc for tc, _ in CompilerMixin._comparison_candidates(net, None)}
    assert 'gcc-egcs-1.1.2-4' in ids
    assert not ids.intersection(SGI + ['gcc-4.4.0-n64'])
    # Explicit project selection still participates; this is not an unavailable compiler.
    cfg['compiler']['toolchain'] = 'ido-5.2'
    assert 'ido-5.2' in {tc for tc, _ in CompilerMixin._comparison_candidates(net, None)}
    assert consoles.default_flags(cfg, 'ido-5.2') == toolchains.get('ido-5.2').flags


@pytest.mark.parametrize('profile,program,suffix', [('ido-4.1','usr/bin/cc','.c'),
    ('ido-5.3-cxx','usr/lib/driver','.c'), ('ido-5.3-cxx','usr/lib/CC','.cpp'), ('ido-6.0','usr/lib/driver','.c')])
def test_irix_driver_uses_pinned_root_and_checks_elf_endianness(tmp_path, monkeypatch, profile, program, suffix):
    from decompnet.consoles.n64 import irix

    emulator = 'usr/bin/qemu-irix-4.0' if profile == 'ido-4.1' else 'usr/bin/qemu-irix'
    for name in [program, emulator]:
        p = tmp_path / name
        p.parent.mkdir(exist_ok=True, parents=True)
        p.touch()
    obj = tmp_path / 'probe.o'
    source = Path('probe' + suffix)
    (tmp_path / source).write_text('original source bytes')
    calls = []
    def run(argv, **kwargs):
        calls.append(argv)
        assert kwargs['check'] and kwargs['timeout'] == 60
        Path(argv[argv.index('-o')+1]).write_bytes(b'\x7fELF\x01\x02')
    monkeypatch.setattr(irix.subprocess, 'run', run)
    monkeypatch.setattr(irix, 'convert_ecoff', lambda _, src, dest: dest.write_bytes(src.read_bytes()))
    monkeypatch.chdir(tmp_path)
    compile_irix(tmp_path, profile, source, obj, Path('include'), ['-O2'])
    assert calls[0][:5] == [str(tmp_path / emulator), '-silent', '-L', str(tmp_path), str(tmp_path / program)]
    assert ('-EB' in calls[0]) == (program != 'usr/lib/CC')
    if suffix == '.cpp':
        assert (tmp_path / 'probe.C').read_bytes() == (tmp_path / source).read_bytes()
        assert 'probe.C' in calls[0]
    assert '-I' + str(tmp_path / 'include') in calls[0]
    def wrong(argv, **kwargs):
        Path(argv[argv.index('-o')+1]).write_bytes(b'\x7fELF\x01\x01')
    monkeypatch.setattr(irix.subprocess, 'run', wrong)
    with pytest.raises(ValueError, match='big-endian ELF32'):
        compile_irix(tmp_path, profile, source, obj, Path('include'), [])


def test_early_ecoff_adapter_serializes_elf_metadata_big_endian(tmp_path):
    converter = tmp_path / 'converter.py'
    converter.write_text('''import struct
class Endian:
    BIG = 2
class EcoffFile:
    code_endian = 2
    @classmethod
    def from_path(cls, path): return cls()
class ElfBuilder:
    ELFDATA2LSB = 1
def save_as_elf(ecoff, path):
    if ecoff.code_endian == Endian.BIG:
        print("Only MIPS-EL files are supported")
        return
    path.write_bytes(bytes([ElfBuilder.ELFDATA2LSB]) + struct.pack('<II', 0x12345678, 0x01020304))
''')
    output = tmp_path / 'probe.o'
    convert_ecoff(converter, tmp_path / 'probe.ecoff', output)
    assert output.read_bytes() == bytes.fromhex('021234567801020304')
    converter.write_text(converter.read_text().replace('code_endian = 2', 'code_endian = 1 # little endian'))
    with pytest.raises(ValueError, match='little-endian code'):
        convert_ecoff(converter, tmp_path / 'probe.ecoff', output)


@pytest.mark.parametrize('tid', SGI + GNU)
def test_installed_comparison_compilers_reach_the_normal_link_judge(tmp_path, tid):
    tc = toolchains.get(tid)
    if not tc.supported or any(not toolchains.installed(t) for t in [tid, *tc.requires]):
        pytest.skip('needs supported host and locally installed packs; never installs proprietary tools in tests')
    if tc.via_vm and not toolchains.linuxvm.status()[0]:
        pytest.skip('needs a prepared Linux compiler runner')
    cfg = compiler_config(tmp_path, {'compiler': {'toolchain': tid, 'sandbox': 'none'}})
    for source in ['int probe(int a,int b){return a+b;}',
                   'extern int target(int); extern int value; int probe(int x){return target(x)+value;}',
                   'float probe(float x){return x*1.25f;}',
                   'int probe(int x){if(x<0)return -x;return x+3;}']:
        result = compile_source(cfg, '', source)
        if not result.ok and 'Exec format error' in result.log:
            pytest.skip('this host cannot execute the installed Linux compiler (no runner for its binary format)')
        assert result.ok, result.log
        fn = extract_function(result.obj, 'probe')
        assert fn.big_endian and result.obj[:6] == b'\x7fELF\x01\x02'
        if source.startswith('int probe(int a'):
            # Independent hand-encoded leaf function; compiler register choice may differ.
            assert fn.code in [bytes.fromhex(h) for h in ['03e0000800851021','03e0000800a41021','03e0000800851020']]
            verdict = link(result.obj, 'probe', RomTarget('probe', 0x80001000, fn.code, []), SymbolTable(), lambda *_: None)
            assert verdict.exact, verdict.problems
        if 'target(' in source:
            assert {'target', 'value'} <= {r.symbol for r in fn.relocs}
            # Place relocations independently, checking the high-half carry for a negative low half.
            linked = bytearray(fn.code)
            references = []
            for r in fn.relocs:
                address = {'target': 0x80010000, 'value': 0x80028000}[r.symbol]
                word = int.from_bytes(linked[r.offset:r.offset+4], 'big')
                if r.type == 4:
                    word = (word & 0xfc000000) | ((address >> 2) & 0x03ffffff)
                elif r.type in (5, 6):
                    word = (word & 0xffff0000) | (((address + 0x8000) >> 16 if r.type == 5 else address) & 0xffff)
                else:
                    pytest.fail(f'unexpected relocation {r}')
                linked[r.offset:r.offset+4] = word.to_bytes(4, 'big')
                references.append((r.offset, r.type, address))
            symbols = SymbolTable([Symbol('target', 0x80010000, kind='func'), Symbol('value', 0x80028000)])
            verdict = link(result.obj, 'probe', RomTarget('probe', 0x80001000, bytes(linked), references), symbols, lambda *_: None)
            assert verdict.exact, verdict.problems


def test_installed_sgi_cxx_frontend_accepts_a_class(tmp_path):
    tid = 'ido-5.3-cxx'
    if not toolchains.get(tid).supported or not toolchains.installed(tid):
        pytest.skip('needs accepted SGI C++ pack on Linux/WSL')
    if toolchains.get(tid).via_vm and not toolchains.linuxvm.status()[0]:
        pytest.skip('needs a prepared Linux compiler runner')
    cfg = compiler_config(tmp_path, {'compiler': {'toolchain': tid, 'sandbox': 'none'}})
    assert cfg.cplusplus
    result = compile_source(cfg, '', 'class Value { public: int x; }; extern "C" int probe(Value *v) { return v->x; }')
    assert result.ok, result.log
    assert extract_function(result.obj, 'probe').big_endian



def _cfe_edit():
    part, _mac = toolchains.get('ido-6.0-tables4').parts
    (edit,) = part['edits']
    return part, edit


def test_four_case_profile_is_pinned_ido_6_with_two_immediates_changed():
    """A game's IDO tabled four cases; the profile is IDO 6.0's pinned archive with both
    `sltiu $at, n, 5` in cfe's case grouping changed to 4, and nothing else."""
    part, edit = _cfe_edit()
    assert {k: v for k, v in part.items() if k != 'edits'} == toolchains.get('ido-6.0').parts[0]
    assert edit['file'] == 'usr/lib/cfe' and edit['before'] != edit['after']
    assert [(old, new) for _, old, new in edit['at']] == [('05', '04'), ('05', '04')]
    assert toolchains.fingerprint(toolchains.get('ido-6.0-tables4'), linux=True) != toolchains.fingerprint(
        toolchains.get('ido-6.0'), linux=True)


def test_edits_refuse_a_file_that_is_not_the_pinned_build(tmp_path):
    from decompnet.linuxvm_worker import edit_files

    part, edit = _cfe_edit()
    cfe = tmp_path / 'usr/lib/cfe'
    cfe.parent.mkdir(parents=True)
    data = bytearray(0x71000)
    for offset, old, _ in edit['at']:
        data[offset] = int(old, 16)
    cfe.write_bytes(bytes(data))
    with pytest.raises(ValueError, match='not the pinned build'):
        edit_files(tmp_path, part)
    assert cfe.read_bytes() == bytes(data)  # refused whole, never half-changed


def test_edits_change_bytes_and_check_both_digests(tmp_path):
    import hashlib

    from decompnet.linuxvm_worker import edit_files

    original = bytes(range(256)) * 4
    changed = bytearray(original)
    changed[0x10] = 0xAA
    target = tmp_path / 'bin/tool'
    target.parent.mkdir()
    target.write_bytes(original)
    target.chmod(0o755)
    digest = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
    part = {'edits': [{'file': 'bin/tool', 'before': digest(original), 'after': digest(bytes(changed)),
                       'at': [[0x10, '10', 'aa']]}]}
    edit_files(tmp_path, part)
    assert target.read_bytes() == bytes(changed) and target.stat().st_mode & 0o111
    with pytest.raises(ValueError, match='not the pinned build'):
        edit_files(tmp_path, part)  # already changed: its digest is no longer the "before"
    bad = {'edits': [{**part['edits'][0], 'before': digest(bytes(changed)), 'at': [[0x10, '11', 'aa']]}]}
    with pytest.raises(ValueError, match='differs at 0x10'):
        edit_files(tmp_path, bad)


def test_ido_5_3_four_case_profile_is_the_pinned_cfront_archive_with_both_immediates_changed():
    """A game built by IDO 5.3 also tabled four cases (an `$at` block copy, so not 6.0): the same two `sltiu $at, n, 5`
    of cfe's case grouping, in 5.3's own cfe, changed to 4."""
    part, mac = toolchains.get('ido-5.3-tables4').parts
    (edit,) = part['edits']
    assert {k: v for k, v in part.items() if k != 'edits'} == toolchains.get('ido-5.3-cxx').parts[0]
    assert edit['file'] == 'usr/lib/cfe' and edit['before'] != edit['after']
    assert [(old, new) for _, old, new in edit['at']] == [('05', '04'), ('05', '04')]


@pytest.mark.parametrize('platform', ['macos-arm64', 'macos-x86_64'])
def test_ido_5_3_four_case_profile_is_built_from_source_and_run_natively_on_a_mac(platform, tmp_path, monkeypatch):
    """No Linux VM: the same two bytes of the same cfe in ido-static-recomp's source, recompiled and run as ido-5.3."""
    monkeypatch.setenv('DECOMPNET_TOOLCHAINS', str(tmp_path))
    monkeypatch.setattr(toolchains, 'current_platform', lambda: platform)
    monkeypatch.setattr(toolchains.wsl, 'wanted', lambda: False)
    monkeypatch.setattr(linuxvm, 'wanted', lambda: True)
    tc = toolchains.get('ido-5.3-tables4')
    assert (tc.cc, tc.cmd, tc.requires, tc.driver) == (['{tc}/cc', '-c'], [], [], '')
    assert tc.supported and not tc.via_vm
    (part,) = tc.parts_for()
    (source,) = [p for p in toolchains.get('ido-5.3').parts if p.get('build')]
    assert {k: v for k, v in part.items() if k not in ('edits', 'platforms')} == {
        k: v for k, v in source.items() if k != 'platforms'}
    (edit,) = part['edits']
    (linux_edit,) = tc.parts_for('linux-x86_64')[0]['edits']
    assert edit == {**linux_edit, 'file': 'ido/5.3/usr/lib/cfe'}
    with pytest.raises(toolchains.ToolchainError, match='accept-license'):
        toolchains.install('ido-5.3-tables4', log=lambda *_: None)
    assert not (tmp_path / 'ido-5.3-tables4').exists()


@pytest.mark.parametrize('platform', ['linux-x86_64', 'windows-x86_64'])
def test_ido_5_3_four_case_profile_still_runs_under_the_emulator_elsewhere(platform, monkeypatch):
    monkeypatch.setattr(toolchains, 'current_platform', lambda: platform)
    tc = toolchains.get('ido-5.3-tables4')
    assert tc.requires == ['runtime-irix-host'] and tc.driver == 'consoles/n64/irix.py' and tc.cmd


@pytest.mark.parametrize('platform', ['macos-arm64', 'macos-x86_64'])
@pytest.mark.parametrize('tid', MAC_NATIVE)
def test_native_mac_packs_need_no_vm_and_no_emulator(tid, platform, monkeypatch):
    monkeypatch.setattr(toolchains, 'current_platform', lambda: platform)
    monkeypatch.setattr(toolchains.wsl, 'wanted', lambda: False)
    monkeypatch.setattr(linuxvm, 'wanted', lambda: True)
    tc = toolchains.get(tid)
    assert tc.supported and not tc.via_vm and tc.requires == []
    assert not any('LD_LIBRARY_PATH' in a or 'GLIBC' in a for a in tc.cmd)
    if tid in GNU:  # the original's own headers and libraries, and its programs built from source
        original, built = tc.parts_for()
        (linux,) = tc.parts_for('linux-x86_64')
        assert (original['url'], original['sha256']) == (linux['url'], linux['sha256'])
        assert 'bin' not in original['keep'] and 'cc1' not in original['keep']
        extras = [k.removesuffix('_url') for k in built if k.endswith('_url')]
        assert built['build'] and extras and all(len(built[f'{k}_sha256']) == 64 for k in extras)
        assert toolchains._GNU_PROBE_OBJECTS[tid]
        return
    (part,) = tc.parts_for()
    (source,) = [p for p in toolchains.get('ido-5.3').parts if p.get('build')]
    if tid == 'ido-4.1':  # not ELF: translated from the Linux pack's own archive (tests/test_ecoff_recomp.py)
        (linux,) = tc.parts_for('linux-x86_64')
        assert (part['url'], part['sha256'], part['build']) == (linux['url'], linux['sha256'], 'ecoff-recomp')
        return
    assert (part['url'], part['sha256'], part['build']) == (source['url'], source['sha256'], source['build'])


def test_gnu_probe_refuses_a_build_that_writes_other_code(tmp_path, monkeypatch):
    """A native GCC is installed only if its object is the original compiler's, byte for byte."""
    import hashlib

    made = {'code': b'original'}

    def run(argv, cwd, **_):
        assert argv[0] == str(tmp_path / 'pack' / 'mips-linux-gcc') and '-O2' in argv
        broken = 'broken.c' in argv
        if not broken:
            (Path(cwd) / 'probe.o').write_bytes(made['code'])
        return SimpleNamespace(returncode=int(broken), stdout='', stderr="`undeclared' undeclared" if broken else '')

    monkeypatch.setattr(toolchains.subprocess, 'run', run)
    monkeypatch.setitem(toolchains._GNU_PROBE_OBJECTS, 'gcc-egcs-1.1.2-4', hashlib.sha256(b'original').hexdigest())
    for name, code in (('good', b'original'), ('bad', b'another')):
        made['code'] = code
        (tmp_path / name).mkdir()
        if name == 'good':
            toolchains._check_gnu_probe('gcc-egcs-1.1.2-4', tmp_path / 'pack', tmp_path / name, 'EGCS')
        else:
            with pytest.raises(toolchains.ToolchainError, match="original compiler's code"):
                toolchains._check_gnu_probe('gcc-egcs-1.1.2-4', tmp_path / 'pack', tmp_path / name, 'EGCS')


def test_original_egcs_runs_with_a_forward_memcpy_on_linux(monkeypatch):
    """Its assembler copies overlapping instructions with memcpy: the runtime's SSSE3 one garbled switch table loads."""
    monkeypatch.setattr(toolchains, 'current_platform', lambda: 'linux-x86_64')
    cmd = toolchains.get('gcc-egcs-1.1.2-4').cmd
    assert cmd[:2] == ['/usr/bin/env', 'GLIBC_TUNABLES=glibc.cpu.hwcaps=-SSSE3,-SSE2']
    assert '{flags}' in cmd and '-I{include}' in cmd and cmd[-1] == '{obj}'


def test_native_ido_6_is_built_from_the_linux_packs_own_archive_and_the_same_edit():
    linux, mac = toolchains.get('ido-6.0').parts
    linux4, mac4 = toolchains.get('ido-6.0-tables4').parts
    assert (mac['irix_url'], mac['irix_sha256']) == (linux['url'], linux['sha256'])
    assert {k: v for k, v in mac4.items() if k != 'edits'} == mac
    ((edit,), (linux_edit,)) = mac4['edits'], linux4['edits']
    assert edit == {**linux_edit, 'file': 'ido/6.0/usr/lib/cfe'}


@pytest.mark.parametrize('tid', ['ido-5.2', 'mipspro-7.4.4'])
def test_native_build_takes_its_programs_from_the_linux_packs_own_archive(tid):
    linux, mac = toolchains.get(tid).parts
    assert (mac['irix_url'], mac['irix_sha256']) == (linux['url'], linux['sha256'])


def test_native_ido_4_1_converts_its_ecoff_with_the_packs_converter(tmp_path, monkeypatch):
    from decompnet.consoles.n64 import irix

    (tmp_path / 'cc').write_text('')
    (tmp_path / 'a.c').write_text('int x;')
    seen = []
    monkeypatch.setattr(irix.subprocess, 'run', lambda argv, **_: seen.append(argv))
    monkeypatch.setattr(irix, 'convert_ecoff', lambda tool, src, dest: (seen.append((tool, src)),
                                                                       dest.write_bytes(b'\x7fELF\x01\x02')))
    compile_irix(tmp_path, 'ido-4.1', tmp_path / 'a.c', tmp_path / 'a.o', tmp_path, ['-O2'], native=True)
    argv, converted = seen
    assert Path(argv[0]) == tmp_path.resolve() / 'cc' and '-EB' in argv
    assert converted == (tmp_path.resolve() / 'ecoff_tool.py', tmp_path / 'a.ecoff')


def test_native_ido_5_3_cxx_runs_cc_for_c_and_ncc_for_cxx(tmp_path, monkeypatch):
    from decompnet.consoles.n64 import irix

    for name in ('cc', 'NCC'):
        (tmp_path / name).write_text('')
    seen = []

    def run(argv, **kwargs):
        seen.append(argv)
        Path(argv[argv.index('-o') + 1]).write_bytes(b'\x7fELF\x01\x02')

    monkeypatch.setattr(irix.subprocess, 'run', run)
    for name in ('a.c', 'a.cpp'):
        (tmp_path / name).write_text('int x;')
        compile_irix(tmp_path, 'ido-5.3-cxx', tmp_path / name, tmp_path / 'a.o', tmp_path, ['-O2'], native=True)
    c, cxx = seen
    assert Path(c[0]).name == 'cc' and '-EB' in c
    assert Path(cxx[0]).name == 'NCC' and '-EB' not in cxx and any(a.endswith('a.C') for a in cxx)
    with pytest.raises(ValueError, match='use_cfront'):
        compile_irix(tmp_path, 'ido-5.3-cxx', tmp_path / 'a.cpp', tmp_path / 'a.o', tmp_path, ['-use_cfront'], native=True)
    assert len(seen) == 2


def test_recompiler_patch_ships_with_the_app():
    from importlib import resources

    names = {p['patch'] for tid in toolchains.registry() for p in toolchains.get(tid).parts if p.get('build') == 'ido-recomp' and p.get('patch')}
    assert names
    for name in names:
        text = resources.files('decompnet').joinpath('patches', 'n64', name).read_text(encoding='utf-8')
        assert '--- a/recomp.cpp' in text and all(f'defined(IDO{n})' in text for n in (52, 60))


@pytest.mark.parametrize('tid,source', [
    ('ido-6.0', 'int g; int probe(int a) { switch (a) { case 0: return g; case 1: g++; return 2; case 2: return g * 3; case 3: g = a; return 9; } return a; }'),
    ('ido-4.1', 'extern int g; int probe(int a) { switch (a) { case 0: return g; case 1: g++; return 2; case 2: return g * 3; case 3: g = a; return 9; case 4: return 5; } return a; }'),
    ('ido-5.2', 'double d; float probe(float x) { return x * 0.1f + d / 3.7; }'),
    ('mipspro-7.4.4', 'double d; float probe(float x) { return x * 0.1f + d / 3.7; }'),
    ('gcc-egcs-1.1.2-4', 'double d; float probe(float x) { return x * 0.1f + d / 3.7; }'),
    ('gcc-4.4.0-n64', 'int g; int probe(int a) { switch (a) { case 0: return g; case 1: g++; return 2; case 2: return g * 3; case 3: g = a; return 9; case 4: return 5; } return a; }'),
    # an array `new`: edgcpfe writes a CVT record without its last argument, and uopt aborted on what was left there
    ('ido-5.3-cxx', 'struct S { int a[4]; S(); }; extern "C" S *probe(int n) { return new S[n]; }'),
    # a template: edgcpfe makes its ii_files folder
    ('ido-5.3-cxx', 'template<class T> T most(T a, T b) { return a > b ? a : b; } extern "C" int probe(int a, int b) { return most(a, b); }'),
])
def test_installed_native_mac_pack_compiles(tid, source, tmp_path):
    if not toolchains.current_platform().startswith('macos-') or not toolchains.installed(tid):
        pytest.skip(f'needs {tid} built on a Mac')
    result = compile_source(compiler_config(tmp_path, {'compiler': {'toolchain': tid}}), '', source)
    assert result.ok, result.log
    assert extract_function(result.obj, 'probe').big_endian


def test_source_build_adds_the_packs_programs_and_refuses_another_archive(tmp_path, monkeypatch):
    """IDO 6.0 isn't in the recompiler's source: its programs come from the pinned pack, checked, before make."""
    import hashlib
    import shutil
    import tarfile

    def pack(name, files):
        tree = tmp_path / name
        for path, data in files.items():
            (tree / path).parent.mkdir(parents=True, exist_ok=True)
            (tree / path).write_bytes(data)
        with tarfile.open(tmp_path / (name + '.tar.gz'), 'w:gz') as tar:
            for item in tree.iterdir():
                tar.add(item, arcname=item.name)
        return tmp_path / (name + '.tar.gz')

    source = pack('source', {'top/ido/5.3/usr/bin/cc': b''})
    irix = pack('irix', {'usr/lib/driver': b'driver', 'usr/lib/cfe': b'cfe', 'usr/lib/other': b'other'})
    seen = []

    def run(argv, cwd, **kwargs):
        ido = Path(cwd) / 'ido/6.0'
        seen.append((argv, {p.relative_to(ido).as_posix(): p.read_bytes() for p in ido.rglob('*') if p.is_file()}))
        out = Path(cwd) / 'build/6.0/out'
        out.mkdir(parents=True, exist_ok=True)
        (out / 'cc').write_bytes(b'built')
        return SimpleNamespace(returncode=0, stdout='', stderr='')

    monkeypatch.setattr(toolchains.shutil, 'which', lambda name: '/usr/bin/' + name)
    monkeypatch.setattr(toolchains.subprocess, 'run', run)
    monkeypatch.setattr(toolchains.limits, 'capped', lambda argv: argv)
    monkeypatch.setattr(toolchains, '_download', lambda url, dest, log: shutil.copyfile(irix, dest))
    part = {'subdir': 'top', 'version': '6.0', 'patch': 'ido-static-recomp-1.2.patch',
            'irix_url': 'https://example.invalid/irix.tar.gz', 'irix_sha256': hashlib.sha256(irix.read_bytes()).hexdigest(),
            'irix_keep': {'usr/lib/driver': 'usr/bin/cc', 'usr/lib/cfe': 'usr/lib/cfe'}}
    (dest := tmp_path / 'dest').mkdir()
    toolchains._build_ido_recomp(source, dest, part, lambda *_: None)
    assert [argv[0] for argv, _ in seen] == ['/usr/bin/patch', 'make', 'make']
    assert all(files == {'usr/bin/cc': b'driver', 'usr/lib/cfe': b'cfe'} for _, files in seen)
    with pytest.raises(toolchains.ToolchainError, match='checksum mismatch'):
        toolchains._build_ido_recomp(source, dest, {**part, 'irix_sha256': '0' * 64}, lambda *_: None)
    assert len(seen) == 3


def test_source_build_patches_the_compiler_before_recompiling_it(tmp_path, monkeypatch):
    """The edits change the IRIX program the recompiler reads, so they apply before make, and a file that isn't the
    pinned one stops the build before anything runs."""
    import hashlib
    import tarfile

    old, new = b'\x05', b'\x04'
    cfe = tmp_path / 'tree/top/ido/5.3/usr/lib/cfe'
    cfe.parent.mkdir(parents=True)
    cfe.write_bytes(old)
    archive = tmp_path / 'source.tar.gz'
    with tarfile.open(archive, 'w:gz') as tar:
        tar.add(tmp_path / 'tree/top', arcname='top')
    seen = []

    def run(argv, cwd, **kwargs):
        seen.append((Path(cwd) / 'ido/5.3/usr/lib/cfe').read_bytes())
        out = Path(cwd) / 'build/5.3/out'
        out.mkdir(parents=True, exist_ok=True)
        (out / 'cc').write_bytes(b'built')
        return SimpleNamespace(returncode=0, stdout='', stderr='')

    monkeypatch.setattr(toolchains.shutil, 'which', lambda name: '/usr/bin/' + name)
    monkeypatch.setattr(toolchains.subprocess, 'run', run)
    part = {'subdir': 'top', 'version': '5.3', 'edits': [{
        'file': 'ido/5.3/usr/lib/cfe', 'before': hashlib.sha256(old).hexdigest(),
        'after': hashlib.sha256(new).hexdigest(), 'at': [[0, '05', '04']]}]}
    (dest := tmp_path / 'dest').mkdir()
    toolchains._build_ido_recomp(archive, dest, part, lambda *_: None)
    assert seen == [new, new] and (dest / 'cc').read_bytes() == b'built'
    part['edits'][0]['before'] = '0' * 64
    with pytest.raises(toolchains.ToolchainError, match='not the pinned build'):
        toolchains._build_ido_recomp(archive, dest, part, lambda *_: None)
    assert len(seen) == 2
