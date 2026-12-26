"""A toolchain that builds C and C++: what doesn't compile as C is tried as C++, and the error the agent reads is
the one that says something."""

from decompnet import compiler
from decompnet.compiler import CompilerConfig, CompileResult, compile_source


def _compilers(monkeypatch, c_log, cpp_log):
    asked = []

    def compile_as(cfg, work, root, source, ext):
        asked.append(ext)
        return CompileResult(False, None, c_log if ext == "c" else cpp_log)
    monkeypatch.setattr(compiler, "_compile_as", compile_as)
    return asked


def test_an_extern_c_function_gets_its_cpp_error(monkeypatch):
    """agbcp refuses C with a bare exit 1: an `extern "C"` function with a C++ mistake (a void* assigned to an int*)
    answered "compiler exited with 1", and two agents dropped functions on it, sure agbcp couldn't build them."""
    asked = _compilers(monkeypatch, "compiler exited with 1", "func.cpp:1: invalid conversion from `void *' to `int *'")
    cfg = CompilerConfig(["unused"], sandbox="none", cplusplus=True)
    result = compile_source(cfg, "", 'extern "C" int f(void *p) { int *q = p; return *q; }')
    assert asked == ["c", "cpp"] and "invalid conversion" in result.log


def test_c_that_the_compiler_explained_keeps_its_c_error(monkeypatch):
    """C that a C++-capable compiler rejected with a reason keeps that reason, not C++'s complaints about it."""
    _compilers(monkeypatch, "func.c:1: parse error before `}'", "func.cpp:1: lots of C++ noise")
    cfg = CompilerConfig(["unused"], sandbox="none", cplusplus=True)
    assert compile_source(cfg, "", "int f(void) { return 0 }").log == "func.c:1: parse error before `}'"
    # (and a silent C compiler's C, with nothing C++ about it, gets C++'s message: the only one there is)
    _compilers(monkeypatch, "compiler exited with 1", "func.cpp:1: parse error before `}'")
    assert compile_source(cfg, "", "int f(void) { return 0 }").log == "func.cpp:1: parse error before `}'"


def test_c_that_compiled_only_as_cpp_says_so(monkeypatch):
    """A prototype that conflicts with the project header's is an error in C and an overload in C++. The C++ compile
    scored 3075 and said nothing; the same C without the prototype was 175."""
    def compile_as(cfg, work, root, source, ext):
        return (CompileResult(False, None, "func.c: In function `f':\nfunc.c:9: conflicting types for `g'\nfunc.c:2: previous declaration of `g'")
                if ext == "c" else CompileResult(True, b"object", "func.cpp:3: warning: unused", language="c++"))
    monkeypatch.setattr(compiler, "_compile_as", compile_as)
    cfg = CompilerConfig(["unused"], sandbox="none", cplusplus=True)
    result = compile_source(cfg, "void g(s32 *);", "void g(u8 *); void f(void) { g(0); }")
    note = compiler.cpp_note(result.log)
    assert result.ok and result.language == "c++" and result.log.endswith("func.cpp:3: warning: unused")
    assert "compiled as C++" in note and note.endswith("The C error: func.c:9: conflicting types for `g'")
    # C++ on purpose, and plain C, have nothing to be told
    assert compiler.cpp_note(compile_source(cfg, "", "void A::g(u8 *) { }").log) == ""
    assert compiler.cpp_note("func.c:3: warning: unused") == ""


def test_prototypes_that_conflict_with_the_header_are_found():
    from decompnet.app.call_signatures import conflicting
    header = "typedef struct S { s32 a; } S;\nvoid g(S *, s32 *, u8, u8 *);\ns32 h(unsigned int a, u8 b[4]);\nvoid k();\nextern f32 m(void);\n"
    assert conflicting("void g(Pft *, u8 **, u8, u8 *);\nvoid f(void) { g(0, 0, 0, 0); }", header) == ["g"]
    assert conflicting("extern void g(S *s, s32 *args, u8 c, u8 *out);\ns32 h(unsigned int, u8 *);\nvoid k(s32);", header) == []
    assert conflicting("s32 m(void);\nvoid g();\nvoid other(u8);", header) == ["m"]
