"""A matched C++ method in an open function's class table names the profile to try (app/class_table_profiles.py), and an
agent's trial under IDO's C++ front end judges C it refuses in the form it takes (cpp_adapt.as_built)."""
import struct
from types import SimpleNamespace

from decompnet import hosted_judge
from decompnet.app import class_table_profiles as tables
from decompnet.app import cpp_adapt, profile_probe
from tests.test_hosted import project

OPEN, METHOD, FAR = 0x80001000, 0x80002000, 0x80003000
OWN = {'toolchain': 'ido-7.1', 'flags': ['-O2', '-mips2']}
NCC = {'toolchain': 'ido-7.1-ncc', 'flags': ['-O2', '-mips2']}


def table(*functions):
    return b''.join(struct.pack('>hHI', 0, 0, f) for f in functions)


ROM = b'\x24\x02\x00\x01' * 4 + table(0, METHOD, 0, OPEN, 0x80002500) + b'\xff' * 16 + table(FAR) + struct.pack('>I', OPEN)


def network(rom=ROM, compilers=None, matched=((METHOD, 'method'),)):
    rows = [{'name': name, 'vram': vram, 'rom_offset': vram & 0xFFFF} for vram, name in matched]
    cfg = {'compiler': OWN, 'function_compilers': {str(METHOD): NCC} if compilers is None else compilers}
    store = SimpleNamespace(all=lambda sql, pid, *wanted: [r for r in rows if r['vram'] in wanted])
    return SimpleNamespace(cfg=lambda proj: cfg, _rom=lambda proj: (rom, []), project_store=lambda pid: store)


PROJ = {'id': 1, 'arch': 'mips', 'big_endian': True}
FN = {'id': 5, 'name': 'open', 'vram': OPEN, 'rom_offset': OPEN & 0xFFFF}


def test_the_functions_of_a_class_table_are_read_from_the_rom():
    assert tables.table_functions(ROM, OPEN) == [0x80002500, METHOD]
    assert tables.table_functions(ROM, FAR) == []
    assert tables.table_functions(ROM, 0x80009000) == []


def test_a_matched_cpp_method_in_the_table_names_the_profile(monkeypatch):
    monkeypatch.setattr('decompnet.project.compiler_for',
                        lambda cfg, vram, fn=None: cfg['function_compilers'].get(str(vram), cfg['compiler']))
    found = tables.neighbour(network(), PROJ, FN, OWN)
    assert found == (NCC, 'method')
    (first, why), (second, _) = tables.candidates(found)
    assert first == NCC and 'beside method' in why and second['flags'] == [*NCC['flags'], tables.MULTIPLY]
    assert tables.candidates((second, 'method'))[1][0]['flags'] == NCC['flags']
    # judged before the rest, with the repairs that make it C++
    facts = profile_probe.Facts(own=OWN, class_table=found, default=OWN)
    planned = profile_probe.target_signs(facts)
    assert [p['toolchain'] for p in planned] == [NCC['toolchain']] * 2 and planned[0]['lead'] and planned[0]['children']
    hint = profile_probe.class_table_hint(network(), PROJ, FN, OWN)
    assert 'beside method' in hint and 'ido-7.1-ncc' in hint and f'with {tables.MULTIPLY}' in hint
    # nothing to say: C++ already, a GCC function, another processor, no C++ in the game, the method not matched
    assert tables.neighbour(network(), PROJ, FN, NCC) is None
    assert tables.neighbour(network(), PROJ, FN, {**OWN, 'toolchain': 'gcc-2.7.2-kmc'}) is None
    assert tables.neighbour(network(), {**PROJ, 'arch': 'ppc'}, FN, OWN) is None
    assert tables.neighbour(network(compilers={}), PROJ, FN, OWN) is None
    assert tables.neighbour(network(matched=()), PROJ, FN, OWN) is None
    assert profile_probe.class_table_hint(network(matched=()), PROJ, FN, OWN) == ''
    # a ROM that can't be read adds no trials and stops nothing
    broken = network()
    broken._rom = lambda proj: 1 / 0
    assert profile_probe.class_table(broken, PROJ, FN, OWN) is None


C = 'void draw();\n\nvoid f(void) {\n    draw(1);\n}\n'


class Judge:
    """Builds only C whose prototypes C++ can call."""
    def _judge_with(self, proj, fn, toolchain, flags, source, **options):
        if '-ncc' in toolchain and 'draw(...)' not in source:
            return False, None, 'error(3229): too many arguments'
        return False, SimpleNamespace(score=715, percent=90.0, render=lambda **k: 'rows', rows=[]), ''


def test_c_the_cpp_front_end_refuses_is_judged_as_it_takes_it():
    exact, diff, built = cpp_adapt.as_built(Judge(), None, None, NCC['toolchain'], [], C)
    assert not exact and diff.score == 715 and 'extern "C" void draw(...);' in built
    assert cpp_adapt.as_built(Judge(), None, None, 'ido-7.1', [], C) is None
    assert cpp_adapt.as_built(Judge(), None, None, NCC['toolchain'], [], built) is None  # nothing left to rewrite


def test_an_agents_trial_and_the_skills_judge_report_the_text_that_builds(tmp_path, monkeypatch):
    net = project(tmp_path)  # a real small ROM project
    source = C.replace('f(void)', 'f8(void)')
    monkeypatch.setattr(net, '_judge_with', Judge()._judge_with)
    monkeypatch.setattr(net, '_toolchain_named', lambda cfg, name: name)
    agent, _ = net.local_agent('a')
    trial = net.try_compiler(agent, 'game', 'f8', NCC['toolchain'], '-O2', source, structured=True)
    assert trial['score'] == 715 and 'draw(...)' in trial['source'] and cpp_adapt.REWRITTEN in trial['text']
    plain = net.try_compiler(agent, 'game', 'f8', 'ido-7.1', '-O2', source, structured=True)
    assert plain['score'] == 715 and 'source' not in plain
    fn = net._function('f8', 'game')
    request = {'slug': 'game', 'function': {'name': 'f8', 'vram': fn['vram'], 'target': bytes(fn['target']).hex()},
               'source': source, 'compiler': NCC}
    reply = hosted_judge.judge(net, request)
    assert reply['score'] is None and reply['as_cpp']['score'] == 715 and 'draw(...)' in reply['as_cpp']['source']
    assert 'as_cpp' not in hosted_judge.judge(net, {**request, 'compiler': OWN})
