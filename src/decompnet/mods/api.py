"""N64Recomp's mod API as it appears in a mod's C: which functions a mod patches, hooks, exports and imports, and the
events it declares and listens to (`scan`). It reads the source as text, the way RecompModTool reads the built mod's
sections, so the Modding tab can check a mod against the project without compiling it, and a native build can apply
it (native.py).

`NATIVE_HEADER` is the `modding.h` a native build compiles a mod with: the same macro names, which there expand to
plain C, because native.py does the patching in the game's source.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# What each macro is called here. A function may carry more than one (an exported patch).
KINDS = {"RECOMP_PATCH": "patch", "RECOMP_FORCE_PATCH": "patch", "RECOMP_EXPORT": "export", "RECOMP_HOOK": "hook",
         "RECOMP_HOOK_RETURN": "hook_return", "RECOMP_CALLBACK": "callback", "RECOMP_IMPORT": "import",
         "RECOMP_DECLARE_EVENT": "event"}
_MACRO = re.compile(r"\b(" + "|".join(sorted(KINDS, key=len, reverse=True)) + r")\b")
# N64Recomp's name for the runtime itself in RECOMP_IMPORT and RECOMP_CALLBACK ("*": recomp_printf, recomp_on_init...)
RUNTIME = "*"
# ... and for the mod itself (its own events and exports): RecompModTool refuses a mod's own id there
SELF = "."
_STORAGE = re.compile(r"\b(?:static|extern|inline|__inline__|__inline)\b")
_NOT_NAMES = {"void", "char", "short", "int", "long", "float", "double", "signed", "unsigned", "const", "volatile",
              "struct", "union", "enum", "register", "restrict"}

NATIVE_HEADER = """\
#ifndef __MODDING_H__
#define __MODDING_H__
/* N64Recomp's mod API for a native build of the decomp (decompdecomp, docs/MODDING.md). The names are the ones
   N64Recomp's mod template declares, so one source builds both ways. Here they expand to plain C: decompdecomp
   applies the patches, hooks and events to the game's own source before it compiles. */
#define DECOMP_NATIVE_MOD 1
#define RECOMP_PATCH
#define RECOMP_FORCE_PATCH
#define RECOMP_EXPORT
#define RECOMP_HOOK(func)
#define RECOMP_HOOK_RETURN(func)
#define RECOMP_CALLBACK(mod, event)
#define RECOMP_IMPORT(mod, func) func;
#define RECOMP_DECLARE_EVENT(func) void func;
/* What the hooked function returned, for a RECOMP_HOOK_RETURN function (librecomp's names). */
signed char recomphook_get_return_s8(void);
unsigned char recomphook_get_return_u8(void);
short recomphook_get_return_s16(void);
unsigned short recomphook_get_return_u16(void);
int recomphook_get_return_s32(void);
unsigned int recomphook_get_return_u32(void);
void *recomphook_get_return_ptr(void);
float recomphook_get_return_float(void);
double recomphook_get_return_double(void);
#endif
"""


@dataclass(frozen=True)
class Signature:
    """A function's head: `ret name(params)`. `names` are its parameters' names, None when one has none (a prototype
    written with types only) or the head is K&R's; `variadic` when it ends with `...`."""
    ret: str
    name: str
    params: str
    names: tuple[str, ...] | None
    variadic: bool = False

    @property
    def returns(self) -> str:
        """The return type without its storage class."""
        return " ".join(_STORAGE.sub(" ", self.ret).split())

    @property
    def result(self) -> str | None:
        """How a result is kept for a return hook: "p" a pointer, "f"/"d" a float or double, "i" another scalar, None
        for void and for a struct returned by value."""
        ret = self.returns
        if "*" in ret:
            return "p"
        words = set(ret.split())
        if not words or words == {"void"} or words & {"struct", "union"}:
            return None
        return "d" if "double" in words else "f" if "float" in words else "i"


@dataclass(frozen=True)
class Use:
    """One use of the API. `kind`: patch, export, hook, hook_return, callback, import or event. `function`: the mod's
    function (for an import or an event, the one declared). `target`: the game function a hook is on, or the event a
    callback listens to; a patch's target is its own name. `mod`: the mod an import or a callback names."""
    kind: str
    function: str
    target: str = ""
    mod: str = ""
    signature: Signature | None = None
    line: int = 0


def code_only(text: str) -> str:
    """The text with comments blanked, the same length, so positions in it are positions in the text. Strings stay:
    the macros' arguments are strings."""
    out, i, n = list(text), 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
        elif text.startswith("//", i):
            end = text.find("\n", i)
            end = n if end < 0 else end
        elif text[i] in "\"'":
            j = i + 1
            while j < n and text[j] != text[i] and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            i = j + 1
            continue
        else:
            i += 1
            continue
        for k in range(i, end):
            if out[k] != "\n":
                out[k] = " "
        i = end
    return "".join(out)


def _group(text: str, at: int) -> int | None:
    """The index after the parenthesis group opening at `at`, or None when it never closes."""
    depth = 0
    for i in range(at, len(text)):
        depth += (text[i] == "(") - (text[i] == ")")
        if depth == 0:
            return i + 1
    return None


def _split(text: str) -> list[str]:
    """The text cut at its top-level commas."""
    parts, depth, start = [], 0, 0
    for i, c in enumerate(text):
        depth += (c in "([{") - (c in ")]}")
        if c == "," and depth == 0:
            parts.append(text[start:i])
            start = i + 1
    return [*parts, text[start:]]


def _parameter_name(parameter: str) -> str | None:
    if pointer := re.search(r"\(\s*\*+\s*(?:const\s+)?(\w+)\s*(?:\[[^\]]*\]\s*)*\)", parameter):
        return pointer[1]  # a function pointer, or a pointer to an array
    words = re.findall(r"[A-Za-z_]\w*", re.sub(r"\[[^\]]*\]", " ", parameter))
    if len(words) < 2 or words[-1] in _NOT_NAMES:
        # one word is a type alone (`s32`), except in a K&R head (`f(a, b)`), which a caller can't declare either
        return None
    return words[-1]


def signature(head: str) -> Signature | None:
    """The signature in a function's head (the text before its body, or a prototype without its `;`); None when it
    isn't one this reader follows (a function returning a function pointer)."""
    head = " ".join(_MACRO.sub(" ", code_only(head)).split())
    opening = None
    for found in re.finditer(r"([A-Za-z_]\w*)\s*\(", head):
        if found[1] not in ("__attribute__", "__declspec"):
            end = _group(head, found.end() - 1)
            if end is not None and not head[end:].strip(" ;"):
                opening = found
                break
            if end is not None and opening is None and not re.search(r"[(]", head[end:]):
                opening = found  # (K&R: declarations follow the list)
                break
    if opening is None:
        return None
    end = _group(head, opening.end() - 1)
    params = head[opening.end():end - 1].strip()
    ret = head[:opening.start()].strip()
    if not ret or "(" in ret:
        return None
    parts = [] if params in ("", "void") else [p.strip() for p in _split(params)]
    variadic = bool(parts) and parts[-1] == "..."
    names = [_parameter_name(p) for p in (parts[:-1] if variadic else parts)]
    return Signature(ret, opening[1], params or "void", None if None in names else tuple(names), variadic)


_OPTION_READ = re.compile(r'\brecomp_get_config_(u32|double|string)\s*\(\s*"([^"\n]*)"\s*\)')


def option_problems(text: str, options) -> list[str]:
    """What is wrong with how a source file reads its mod's options (options.py): an option the manifest doesn't
    declare, or a text read as a number and the reverse. N64Recomp's runtime answers both with 0 or no text and says
    nothing, so they are caught here. A key the C works out as it runs isn't checked."""
    clean, declared, problems = code_only(text), {o.id: o for o in options}, []
    for found in _OPTION_READ.finditer(clean):
        getter, option = found[1], declared.get(found[2])
        where = f"line {clean.count(chr(10), 0, found.start()) + 1}: "
        if option is None:
            problems.append(f"{where}it reads the option {found[2]!r}, which the mod doesn't declare "
                            "([[manifest.config_options]])")
        elif (getter == "string") != (option.type == "String"):
            problems.append(f"{where}{option.id} is a {option.type}: read it with " + (
                "recomp_get_config_string" if option.type == "String" else
                "recomp_get_config_double" if option.type == "Number" else "recomp_get_config_u32"))
    return problems


def _string(argument: str) -> str:
    return argument.strip().strip('"')


def scan(text: str) -> tuple[list[Use], list[str]]:
    """The API's uses in a mod's source file, and what couldn't be read (sentences naming the line)."""
    clean, uses, problems = code_only(text), [], []
    at = 0
    while found := _MACRO.search(clean, at):
        macro, kind, line = found[1], KINDS[found[1]], clean.count("\n", 0, found.start()) + 1
        at = found.end()
        if re.match(r"[ \t]*#[ \t]*(?:define|undef|ifdef|ifndef|if)\b", clean[clean.rfind("\n", 0, found.start()) + 1:found.start()]):
            continue  # a header defining or testing the macro, not a use
        arguments = []
        after = re.match(r"\s*\(", clean[at:])
        if kind in ("hook", "hook_return", "callback", "import", "event"):
            end = _group(clean, at + after.end() - 1) if after else None
            if end is None:
                problems.append(f"line {line}: {macro} needs its arguments in parentheses")
                continue
            arguments = [a.strip() for a in _split(clean[at + after.end():end - 1])]
            at = end
        if kind in ("import", "event"):
            # An event is written without a return type, as N64Recomp's modding.h adds `void` itself:
            # RECOMP_DECLARE_EVENT(on_x(s32 a)). With one, the mod builds natively and fails for the recompiler.
            written = ("void " if kind == "event" else "") + arguments[-1] if arguments else ""
            declared = signature(written) if len(arguments) == (2 if kind == "import" else 1) else None
            if declared is None or (kind == "event" and declared.ret != "void"):
                problems.append(f"line {line}: {macro} takes " + (
                    "a mod's id and a function's prototype" if kind == "import" else
                    "the event's name and arguments, with no return type (an event returns nothing): "
                    f"{macro}(on_event(s32 value))"))
                continue
            uses.append(Use(kind, declared.name, mod=_string(arguments[0]) if kind == "import" else "",
                            signature=declared, line=line))
            continue
        # the function this macro is on: its head runs to the body's brace (other macros of the API may stand between)
        brace, stop = clean.find("{", at), clean.find(";", at)
        if brace < 0 or 0 <= stop < brace:
            problems.append(f"line {line}: {macro} goes before a function's definition")
            continue
        head = clean[at:brace]
        defined = signature(re.sub(r"\bRECOMP_(?:HOOK_RETURN|HOOK|CALLBACK)\s*\([^)]*\)", " ", head))
        if defined is None:
            problems.append(f"line {line}: the function after {macro} couldn't be read")
            continue
        if kind in ("hook", "hook_return"):
            if len(arguments) != 1 or not re.fullmatch(r'"[^"\s]+"', arguments[0]):
                problems.append(f'line {line}: {macro} takes the game function\'s name in quotes: {macro}("func_80012345")')
                continue
            uses.append(Use(kind, defined.name, target=_string(arguments[0]), signature=defined, line=line))
        elif kind == "callback":
            if len(arguments) != 2 or not re.fullmatch(r"[A-Za-z_]\w*", arguments[1]):
                problems.append(f'line {line}: {macro} takes a mod\'s id and an event: {macro}("other_mod", on_event)')
                continue
            uses.append(Use(kind, defined.name, target=arguments[1], mod=_string(arguments[0]), signature=defined, line=line))
        else:
            uses.append(Use(kind, defined.name, target=defined.name if kind == "patch" else "", signature=defined, line=line))
    return uses, problems
