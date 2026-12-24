"""The reader of inline assembly (inline_asm.py): what counts as it, and what the user's allowance lets through."""
import pytest

from decompnet import inline_asm
from decompnet.compiler import SourceRejected, check_source

DELAY = '#define DELAY() asm("mov r3, r3\\n\\tnop\\n\\tnop\\n\\tnop")\n'

ALLOWED = {
    'macro': (DELAY + 'void f(void) { *(volatile int *)4 = 1; DELAY(); *(volatile int *)4 = 0; }', 4),
    'two statements': ('int g(int);\nint f(int a) { a++; asm("mov r0, ip\\n\\tpush {r0}"); g(a); '
                       'asm("pop {r0}\\n\\tmov ip, r0"); return a; }', 4),
    'pc before a jump': ('void f(void (*g)(void)) { __asm__ volatile ("mov r2, pc" : : : "r2"); g(); }', 1),
    'operands': ('int f(int x) { int y = 0; __asm__("add %0, %1" : "=r"(y) : "r"(x + 1) : "cc", "memory"); return y; }', 1),
    'mips': ('void f(void) { g(); __asm__("lw $v0, 0x10($a0); nop"); }', 2),
    'ppc': ('void f(void) { g(); asm("add. r3, r4, r5\\ndcbf 0, r3"); }', 2),
    'block': ('void f(void) { g(); __asm { mov eax, [ebx+4]\n nop } g(); }', 2),
    'branch': ('void f(int a) { if (a) { asm("nop"); } else asm("nop"); }', 2),
    'joined strings': ('void f(void) { g(); asm("nop\\n"\n "nop"); }', 2),
    'helper used twice': ('static inline void d(void) { asm("nop"); } void f(void) { d(); d(); }', 3),
    'nested macros': ('#define A asm("nop")\n#define B A; A\nvoid f(void) { g(); B; B; }', 4),
}


@pytest.mark.parametrize('name', ALLOWED)
def test_short_statements_pass_only_with_the_allowance(name):
    source, count = ALLOWED[name]
    assert inline_asm.present(source)
    total, plain = inline_asm.check(source, 12)
    assert total == count and not inline_asm.present(plain)
    check_source(source, inline_asm=12)
    for refused in ({}, {'inline_asm': 0}, {'inline_asm': count - 1}):
        with pytest.raises(SourceRejected):
            check_source(source, **refused)


BODY = 'void f(void) {{ g(); asm("{}"); }}'
REFUSED = {
    **{f'directive {i}': BODY.format(text) for i, text in enumerate((
        '.incbin \\"/etc/passwd\\"', '.include \\"x\\"', '.byte 1', '.word 0x46c046c0', '.short 1', '.section .data', '.org 4',
        '.set x, 1', 'nop\\n.incbin \\"x\\"', 'nop; .word 1', 'nop\\n\\t .align 2', 'dcd 1', 'DCB 1', 'x dcd 1', 'db 1',
        'x equ 5', '_emit 0x90', 'incbin x', 'include x', 'opword 1', 'dc.l 4', 'x = 5', 'ldr r0, =0x1234', 'here: nop',
        '1: b 1b', 'b .', '\\x2eword 1', '\\056word 1', 'nop /* x */', 'nop\\\\n.word 1', '%.word 1', '%0 1'))},
    'eight in one': BODY.format('\\n'.join(['nop'] * 8)),
    'top level': 'asm("nop"); void f(void) { g(); }',
    'whole function': 'asm void f(void) { nop }',
    'naked': '__attribute__((naked)) void f(void) { asm("nop"); }',
    'naked among others': '__attribute__((noinline, __naked__)) void f(void) { g(); asm("nop"); }',
    'declspec naked': '__declspec(naked) void f(void) { __asm { nop } }',
    'section text': 'void h(void) __attribute__((__section__("a\\n.incbin"))); void f(void) { g(); asm("nop"); }',
    'variable name': 'void f(void) { extern int x asm("nop"); g(x); asm("nop"); }',
    'function name': 'void f(void) { extern int x(void) asm("nop"); x(); }',
    'register': 'void f(void) { register int x asm("r4") = 1; g(x); }',
    'register by macro': '#define R4 asm("r4")\nvoid f(void) { register int x R4 = 1; g(x); }',
    'argument': '#define TWICE(x) x x\nvoid f(void) { TWICE(asm("nop");) }',
    'macro as argument': DELAY + '#define TWICE(x) x x\nvoid f(void) { TWICE(DELAY();) }',
    'text from a macro': '#define T ".word 1"\nvoid f(void) { g(); asm(T); }',
    'text after a string': '#define T ".word 1"\nvoid f(void) { g(); asm("nop\\n" T); }',
    'macro in a block': '#define nop _emit 0x90\nvoid f(void) { g(); __asm { nop } }',
    'data in a block': 'void f(void) { g(); __asm { _emit 0x90 } }',
    'constraint': 'void f(void) { g(); asm("nop" : : "r\\n.word 1"(1)); }',
    'macro used too often': DELAY + 'void f(void) { DELAY(); DELAY(); DELAY(); DELAY(); }',
    'goto': 'void f(void) { asm goto ("nop" : : : : out); out: g(); }',
    'half pasted': '#define C(a, b) a##b\nvoid f(void) { asm("nop"); C(as, m)(".word 1"); }',
    'macro with a brace': '#define OPEN {\nvoid f(void) OPEN asm("nop"); }',
    'trigraph': 'void f(void) { asm("nop??/\\n"); }',
}


@pytest.mark.parametrize('name', REFUSED)
def test_everything_else_stays_refused_with_the_allowance(name):
    with pytest.raises(SourceRejected):
        check_source(REFUSED[name], inline_asm=12)


HIDDEN = {
    'splice': 'void f(void) { as\\\nm(".incbin \\"x\\""); }',
    'paste': '#define C(a, b) a##b\nvoid f(void) { C(as, m)("nop"); }',
    'paste through macros': '#define C(a, b) a##b\n#define D(a, b) C(a, b)\n#define X __a\nvoid f(void) { D(X, sm__)("nop"); }',
    'digraph paste': '%:define C(a, b) a%:%:b\nvoid f(void) { C(as, m)("nop"); }',
    'quotes in skipped text': "#if 0\n'\n#endif\nasm(\"nop\");\n#if 0\n'\n#endif\n",
    'quote in an old string': 'char *s = "a\nb"; void f(void) { asm("nop"); } char *t = "c\nd";',
    'c89 comment': 'int x = 8 //* */ 2; asm("nop");\n;',
    'trigraph splice': 'void f(void) { as??/\nm("nop"); }',
    'loose splice': '// a \\ \nasm("nop");\nint x;',
    'msvc': 'void f(void) { _asm { nop } }',
}


@pytest.mark.parametrize('name', HIDDEN)
def test_hidden_assembly_is_found(name):
    assert inline_asm.present(HIDDEN[name])
    for given in ({}, {'inline_asm': 0}):
        with pytest.raises(SourceRejected):
            check_source(HIDDEN[name], **given)


@pytest.mark.parametrize('source', [
    '/* asm */ char *s = "asm(\\"nop\\")"; // __asm__',
    "// don't use asm here\nint f(void) { return 'a'; }",
    'int D_asm; int f(int a, int s, int m) { return a + s * m + D_asm; }',
    '#define C(a, b) a##b\nint C(D_, 80001234); int f(int a, int s, int m) { return a + s + m; }',
    '#error don\'t\nint f(void) { return 1; }',
    '#define M(x) \\\n  ((x) + 1)\nint f(int a) { return M(a); }',
])
def test_plain_c_is_plain(source):
    assert not inline_asm.present(source)
    check_source(source)
    check_source(source, inline_asm=0, context='#define OTHER 1\n')


def test_a_header_cannot_bring_assembly_in():
    header = ('#define STOP() __asm__("nop")\n#define DATA() __asm__(".word 1")\n#define UNUSED 1\n'
              'static inline void rest(void) { asm("nop"); }\nextern int old(void) __asm__("new_name");\n#define P(a, b) a##b\n')
    plain = 'int f(void) { return UNUSED + old(); }'
    check_source(plain, inline_asm=0, context=header)
    for use in ('STOP();', 'DATA();', 'rest();', 'P(as, m)("nop");'):
        source = f'void f(void) {{ g(); {use} }}'
        check_source(source)  # (a caller that doesn't give the header reads the source alone, as before)
        with pytest.raises(SourceRejected):
            check_source(source, inline_asm=0, context=header)
    check_source('void f(void) { g(); STOP(); rest(); }', inline_asm=2, context=header)
    for source, allowed in (('void f(void) { g(); STOP(); rest(); }', 1), ('void f(void) { g(); DATA(); }', 12),
                            ('void f(void) { int x STOP(); }', 12)):
        with pytest.raises(SourceRejected):
            check_source(source, inline_asm=allowed, context=header)
    with pytest.raises(SourceRejected):  # assembled with every function, whatever its C says
        check_source(plain, inline_asm=12, context='asm(".incbin \\"x\\"");\n')


def test_the_limit_keeps_a_function_c():
    assert [inline_asm.limit(n) for n in (None, 0, 1, 8, 40, 800)] == [0, 0, 0, 4, 12, 12]
