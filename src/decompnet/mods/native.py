"""A set of mods applied to the decomp's own C, for a build that isn't a static recompiler's: the port, or a
project's own build. N64Recomp's loader swaps functions at run time; here the same thing is done to the source before
it compiles, so the mod's C is unchanged.

- A patch (`RECOMP_PATCH ret f(...)`) defines `f`; the game's own definition of `f` is renamed `mod_original_f`, so
  every caller reaches the mod's. A function the project has no C for yet is simply defined by the mod.
- A hook (`RECOMP_HOOK("f")`, `RECOMP_HOOK_RETURN("f")`): the game's `f` is renamed the same way, and a new `f` with
  its exact head is written beside it, in its own file where its types are known: it calls the entry hooks with the
  arguments, the original, then the return hooks (which read the result with `recomphook_get_return_*`).
- An event (`RECOMP_DECLARE_EVENT(void on_x(...))`) gets a definition in the file that declares it, calling every
  callback registered for it by any mod in the set, in the mods' order.
- Exports and imports are plain C functions and prototypes, joined by the linker.
- The runtime's option getters (`recomp_get_config_u32` and its siblings, options.py) are written here, one set per
  mod because each mod has its own options: `mods_options.c`. In a port with a host they ask it for the player's
  value (consoles/n64/port_wasm/mod_options.c); elsewhere they give the default until the build's own code calls
  `decomp_mod_option_set`.

`apply` returns the files to write and what couldn't be applied, in sentences for the Modding tab: nothing is applied
by halves (a mod with a problem is left out whole), because a game with half a mod is harder to debug than one
without it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from ..forks import csource
from . import api
from . import options as mod_options

ORIGINAL = "mod_original_{}"
HEADER = "modding.h"
RUNTIME = "mods_runtime.c"
OPTIONS = "mods_options.c"
_READS = re.compile(r"\brecomp_(?:get_config_(?:u32|double|string)|free_config_string)\b")
_KINDS = (("i", "long long"), ("d", "double"), ("f", "float"), ("p", "void *"))
_RETURN = ("#ifndef DECOMP_MOD_RETURN\n#define DECOMP_MOD_RETURN\nunion decomp_mod_return { "
           + " ".join(f"{c_type} {member};".replace("* ", "*") for member, c_type in _KINDS)
           + " };\n#endif\nextern union decomp_mod_return decomp_mod_return;\n")
_GETTERS = (("s8", "signed char", "i"), ("u8", "unsigned char", "i"), ("s16", "short", "i"), ("u16", "unsigned short", "i"),
            ("s32", "int", "i"), ("u32", "unsigned int", "i"), ("ptr", "void *", "p"), ("float", "float", "f"),
            ("double", "double", "d"))


def runtime_source() -> str:
    """The C behind `recomphook_get_return_*`: one slot, written by a hooked function as it returns."""
    return ("/* decompdecomp mods: what a hooked function returned, for its return hooks (mods/native.py). */\n"
            + _RETURN.replace("extern union", "union")
            + "".join(f"{c_type} recomphook_get_return_{name}(void) {{ return ({c_type})decomp_mod_return.{member}; }}\n"
                      for name, c_type, member in _GETTERS))


# How a mod's options are read, after its table. Text goes round a few buffers instead of the recompiler's heap, so a
# mod that keeps one string while reading the next still has it; freeing one is then nothing to do.
_OPTION_READER = r"""
#define DECOMP_MOD_TEXTS 16
static char decomp_mod_texts[DECOMP_MOD_TEXTS][256];
static int decomp_mod_next_text;

static struct decomp_mod_option *decomp_mod_option_find(struct decomp_mod_option *o, const char *id) {
    int i;
    for (; o->id; o++) {
        for (i = 0; o->id[i] && o->id[i] == id[i]; i++) {}
        if (o->id[i] == id[i]) return o;
    }
    return 0;
}

static double decomp_mod_option_double(struct decomp_mod_option *o) {
    if (!o || o->text) return 0;
    READ_NUMBER
}

static unsigned long decomp_mod_option_u32(struct decomp_mod_option *o) {
    double value = decomp_mod_option_double(o); /* a whole number the way the runtime cuts it, signed first */
    if (value >= 2147483647.0) return 2147483647UL;
    if (value <= -2147483648.0) return 2147483648UL;
    return (unsigned int)(int)value;
}

static char *decomp_mod_option_string(struct decomp_mod_option *o) {
    char *out = decomp_mod_texts[decomp_mod_next_text];
    int i;
    if (!o || !o->text) return 0;
    decomp_mod_next_text = (decomp_mod_next_text + 1) % DECOMP_MOD_TEXTS;
    READ_TEXT
    for (i = 0; i < 255 && o->text[i]; i++) out[i] = o->text[i];
    out[i] = 0;
    return out;
}
"""
_FROM_HOST = ("return decomp_mod_option_number(o->key, o->number);",
              "if (decomp_mod_option_text(o->key, out, 256)) return out;")
_FROM_TABLE = ("return o->number;", "")
_SETTER = """
/* For the build's own settings: give a mod's option the player's value (a switch's 0 or 1, a choice's number from 0,
   a number; or a text, which must stay where it is). Nothing here checks it against the option's range. */
int decomp_mod_option_set(const char *mod, const char *id, double number, const char *text) {
    int m;
    for (m = 0; decomp_mods[m].id; m++) {
        int i;
        struct decomp_mod_option *o;
        for (i = 0; decomp_mods[m].id[i] && decomp_mods[m].id[i] == mod[i]; i++) {}
        if (decomp_mods[m].id[i] != mod[i] || !(o = decomp_mod_option_find(decomp_mods[m].options, id))) continue;
        if (o->text) { if (text) o->text = text; }
        else o->number = number;
        return 1;
    }
    return 0;
}
"""


def _c(text: str) -> str:
    """A C string of the text's UTF-8 bytes. Octal, whose three digits end by themselves, unlike hex."""
    return '"' + "".join(chr(b) if 32 <= b < 127 and chr(b) not in '"\\?' else f"\\{b:03o}"
                         for b in text.encode("utf-8")) + '"'


def options_source(mods: list["Mod"], host: bool) -> str:
    """The C behind the option getters of the mods that read options."""
    number, text = _FROM_HOST if host else _FROM_TABLE
    out = ["/* decompdecomp mods: the mods' options and the functions that read them (mods/native.py, docs/MODDING.md). */",
           "struct decomp_mod_option { const char *key, *id; double number; const char *text; };"]
    if host:
        out += ["double decomp_mod_option_number(const char *key, double fallback);",
                "int decomp_mod_option_text(const char *key, char *out, int size);"]
    out.append(_OPTION_READER.replace("READ_NUMBER", number).replace("READ_TEXT", text))
    for mod in mods:
        rows = []
        for o in mod.options:
            value = o.choices.index(o.default) if o.type == "Enum" else 0 if o.type == "String" else float(o.default)
            rows.append(f"    {{{_c(mod_options.line_key(mod.id, o.id))}, {_c(o.id)}, {float(value)!r}, "
                        f"{_c(o.default) if o.type == 'String' else 0}}},\n")
        table = f"decomp_mod_{mod.id}_options"
        out.append(f"static struct decomp_mod_option {table}[] = {{\n{''.join(rows)}    {{0, 0, 0, 0}}}};")
        out += [f"{c_type}mod_{mod.id}_get_config_{name}(const char *id) "
                f"{{ return decomp_mod_option_{name}(decomp_mod_option_find({table}, id)); }}"
                for name, c_type in (("u32", "unsigned long "), ("string", "char *"))]
        out += [f"double mod_{mod.id}_get_config_double(const char *id) "
                f"{{ return decomp_mod_option_double(decomp_mod_option_find({table}, id)); }}",
                f"void mod_{mod.id}_free_config_string(char *text) {{ (void)text; }}"]
    if not host:
        out.append("static struct { const char *id; struct decomp_mod_option *options; } decomp_mods[] = {\n"
                   + "".join(f"    {{{_c(m.id)}, decomp_mod_{m.id}_options}},\n" for m in mods) + "    {0, 0}};")
        out.append(_SETTER)
    return "\n".join(out) + "\n"


def _own_getters(mod_id: str, file: str) -> str:
    """The lines before a mod's file that give it its own option getters, the file's own line numbers kept."""
    return "".join(f"#define recomp_{name} mod_{mod_id}_{name}\n" for name in (
        "get_config_u32", "get_config_double", "get_config_string", "free_config_string")) + f'#line 1 "{file}"\n'


@dataclass
class Mod:
    """A mod's sources: {file name: C}. Headers of its own ride along in `headers`; `options`: what its manifest
    declares."""
    id: str
    sources: dict[str, str]
    headers: dict[str, str] = field(default_factory=dict)
    options: tuple[mod_options.Option, ...] = ()

    @property
    def reads_options(self) -> bool:
        return any(_READS.search(text) for text in (*self.sources.values(), *self.headers.values()))


@dataclass
class Applied:
    """`sources`: the game's files that changed and the files added, {name: text}; `headers`: headers to add;
    `problems`: {mod id: sentences} of the mods left out; `notes`: what a user should know of the ones applied;
    `patched`, `hooked`: the game functions changed, {function: mod ids}; `applied`: the mods in the build."""
    sources: dict[str, str] = field(default_factory=dict)
    headers: dict[str, str] = field(default_factory=dict)
    problems: dict[str, list[str]] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    patched: dict[str, list[str]] = field(default_factory=dict)
    hooked: dict[str, list[str]] = field(default_factory=dict)
    applied: list[str] = field(default_factory=list)


def file_name(mod_id: str, name: str) -> str:
    """A mod's source file in the build, apart from the game's files and other mods'."""
    return f"mod_{mod_id}_{name}"


class _Game:
    """The game's C, read a file at a time and only for the functions the mods name: `file_of(function)` is the file
    that would define it (None: no file), `text_of(file)` its text (None: not there)."""

    def __init__(self, file_of, text_of):
        self.file_of, self.text_of, self.found, self.texts = file_of, text_of, {}, {}

    def text(self, file: str) -> str | None:
        if file not in self.texts:
            self.texts[file] = self.text_of(file)
        return self.texts[file]

    def definition(self, name: str) -> tuple[str, int, int] | None:
        """(file, start, end) of the function's definition, or None when it has no C."""
        if name not in self.found:
            self.found[name] = None
            file = self.file_of(name)
            text = self.text(file) if file else None
            if text and (span := csource.find(text, name)) and text[span[0]:span[1]].rstrip().endswith("}"):
                self.found[name] = (file, *span)  # (an assembly stub's one line isn't C to wrap or set aside)
        return self.found[name]


def _head(text: str, start: int, end: int) -> tuple[str, int]:
    """A definition's head (before its body) and where the body's brace is."""
    brace = start + api.code_only(text[start:end]).index("{")
    return text[start:brace], brace


def _renamed(head: str, name: str) -> str:
    return re.sub(rf"\b{re.escape(name)}(?=\s*\()", ORIGINAL.format(name), head, count=1)


def _wrapper(head: str, sig: api.Signature, entry: list[api.Use], leave: list[api.Use]) -> str:
    """The function that stands where a hooked one was."""
    arguments = ", ".join(sig.names)
    call = f"{ORIGINAL.format(sig.name)}({arguments})"
    kind, void = sig.result, sig.returns == "void"
    lines = [f"/* decompdecomp mods: {sig.name} runs its mods' hooks around the game's own code (docs/MODDING.md). */"]
    if leave:
        lines.append(_RETURN.rstrip("\n"))
    # (an entry hook may take the function's arguments or none: a call must agree with its definition exactly, or a
    # WebAssembly build traps on it)
    bare = {use.function for use in entry if use.signature.names == () and sig.names}
    lines += [f"void {use.function}({'void' if use.function in bare else sig.params});" for use in entry]
    lines += [f"void {use.function}(void);" for use in leave]
    body = [f"    {use.function}({'' if use.function in bare else arguments});" for use in entry]
    if void:
        body.append(f"    {call};")
    else:
        body.append(f"    {sig.returns} mod_result = {call};")
        if leave and kind:
            cast = dict(_KINDS)[kind]
            body.append(f"    decomp_mod_return.{kind} = ({cast})mod_result;")
    body += [f"    {use.function}();" for use in leave]
    if not void:
        body.append("    return mod_result;")
    return "\n".join(lines) + "\n" + head.rstrip() + " {\n" + "\n".join(body) + "\n}\n"


def apply(mods: list[Mod], *, file_of, text_of, has_code=lambda name: True, host: bool = False) -> Applied:
    """The mods applied to the game's C. `file_of(function)`: the file that defines the function (a ROM project's
    save has one file per function; a project's row names its unit's source), None for none; `text_of(file)`: that
    file's text. `has_code(function)`: whether the build has the function at all when no C defines it (a port runs
    the original's code for it), for a patch of one. Only the files of the functions the mods name are read. `host`:
    the build is a port whose host answers `decomp_mod_option_number` and `_text` with the player's values."""
    game, out = _Game(file_of, text_of), Applied(headers={HEADER: api.NATIVE_HEADER,
                                                          mod_options.HEADER: mod_options.HEADER_TEXT})
    uses: dict[str, list[tuple[str, api.Use]]] = {}
    for mod in mods:
        problems = []
        uses[mod.id] = []  # (a mod whose last file was deleted has none: the tab still lists it)
        for file, text in sorted(mod.sources.items()):
            found, unread = api.scan(text)
            problems += [f"{file}, {p}" for p in (*unread, *api.option_problems(text, mod.options))]
            # A mod names itself "." (its own events and exports). Its id there builds here and is refused by
            # RecompModTool ("not a registered dependency"), so it is refused here too: one source, both ways.
            problems += [f'{file}, line {use.line}: a mod names itself "." in RECOMP_{use.kind.upper()}, not by its '
                         f'id: RECOMP_{use.kind.upper()}(".", …)' for use in found if use.mod == mod.id]
            uses[mod.id] += [(file, replace(use, mod=mod.id) if use.mod == api.SELF else use)
                                                   for use in found]
        if problems:
            out.problems[mod.id] = problems
    # Which mods can be applied: decided for the whole set before a file is touched, a mod's problems taking it out and
    # then whatever leaned on it (a hook on a function another mod no longer patches is fine; a duplicate isn't).
    left = [m for m in mods if m.id not in out.problems]
    while True:
        problems = _conflicts(game, left, uses, has_code)
        if not problems:
            break
        for mod_id, sentences in problems.items():
            out.problems.setdefault(mod_id, []).extend(sentences)
        left = [m for m in left if m.id not in problems]
    out.applied = [m.id for m in left]
    if not left:
        return out

    def every(kind):
        return [(m.id, file, use) for m in left for file, use in uses[m.id] if use.kind == kind]

    changed: dict[str, str] = {}
    targets: dict[str, dict[str, list]] = {}
    for mod_id, _file, use in every("patch"):
        targets.setdefault(use.target, {"patch": [], "hook": [], "hook_return": []})["patch"].append((mod_id, use))
        out.patched.setdefault(use.target, []).append(mod_id)
    for kind in ("hook", "hook_return"):
        for mod_id, _file, use in every(kind):
            targets.setdefault(use.target, {"patch": [], "hook": [], "hook_return": []})[kind].append((mod_id, use))
            if mod_id not in out.hooked.setdefault(use.target, []):
                out.hooked[use.target].append(mod_id)
    # Each game file's edits, last first, so earlier positions stay true.
    edits: dict[str, list[tuple[int, int, str]]] = {}
    for name, how in targets.items():
        where = game.definition(name)
        if where is None:
            out.notes.append(f"{name} has no C in this project yet: {how['patch'][0][0]}'s patch is its only definition")
            continue
        file, start, end = where
        text = game.text(file)
        head, brace = _head(text, start, end)
        replacement = _renamed(head, name) + text[brace:end]
        if how["hook"] or how["hook_return"]:
            replacement = (replacement.rstrip("\n") + "\n\n"
                           + _wrapper(head, api.signature(head), [u for _, u in how["hook"]],
                                      [u for _, u in how["hook_return"]]))
        edits.setdefault(file, []).append((start, end, replacement))
    for file, spans in edits.items():
        text = game.text(file)
        for start, end, replacement in sorted(spans, reverse=True):
            text = text[:start] + replacement + text[end:]
        changed[file] = text
    events = {(m.id, use.function): (file, use) for m in left for file, use in uses[m.id] if use.kind == "event"}
    listeners: dict[tuple[str, str], list[api.Use]] = {}
    for _mod_id, _file, use in every("callback"):
        if (use.mod, use.target) in events:
            listeners.setdefault((use.mod, use.target), []).append(use)
        elif use.mod == api.RUNTIME:
            out.notes.append(f"{use.function} listens to the recompiler runtime's own event {use.target}, which only "
                             "N64Recomp raises: nothing calls it in a native build")
    for mod in left:
        for file, text in sorted(mod.sources.items()):
            glue = []
            for (owner, event), (declared_in, use) in sorted(events.items()):
                if owner != mod.id or declared_in != file:
                    continue
                heard, sig = listeners.get((owner, event), []), use.signature
                glue += [f"{sig.returns} {u.function}({sig.params});" for u in heard]
                glue.append(f"{sig.returns} {event}({sig.params}) {{\n"
                            + "".join(f"    {u.function}({', '.join(sig.names)});\n" for u in heard) + "}")
            if glue:
                text = (text.rstrip("\n") + "\n\n/* decompdecomp mods: this file's events call their callbacks "
                        "(docs/MODDING.md). */\n" + "\n".join(glue) + "\n")
            changed[file_name(mod.id, file)] = _own_getters(mod.id, file) + text if mod.reads_options else text
        for name, text in mod.headers.items():
            if name != HEADER:
                out.headers[name] = text
    if any(how["hook_return"] for how in targets.values()):
        changed[RUNTIME] = runtime_source()
    if reading := [m for m in left if m.reads_options]:
        changed[OPTIONS] = options_source(reading, host)
    out.sources = changed
    return out


def _conflicts(game: _Game, mods: list[Mod], uses, has_code) -> dict[str, list[str]]:
    """What stops each mod of the set from being applied, {mod id: sentences}; empty when all of them can be."""
    problems: dict[str, list[str]] = {}

    def problem(mod_id, sentence):
        if sentence not in problems.setdefault(mod_id, []):
            problems[mod_id].append(sentence)

    ids = {m.id for m in mods}
    patched: dict[str, str] = {}
    defined: dict[str, str] = {}
    events = {(m.id, use.function): use for m in mods for _, use in uses[m.id] if use.kind == "event"}
    exported = {(m.id, use.function) for m in mods for _, use in uses[m.id] if use.kind == "export"}
    for mod in mods:
        for file, use in uses[mod.id]:
            where, sig = f"{file}, line {use.line}", use.signature
            if use.kind in ("export", "hook", "hook_return", "callback"):  # (two patches of one function: below)
                other = defined.setdefault(use.function, mod.id)
                if other != mod.id:
                    problem(mod.id, f"{where}: {other} also defines a function called {use.function}; one build has "
                                    "room for one, so rename it in one of the mods")
            if use.kind == "patch":
                other = patched.setdefault(use.target, mod.id)
                if other != mod.id:
                    problem(mod.id, f"{where}: {other} already replaces {use.target}, and a function has one replacement")
                found = game.definition(use.target)
                if found is None and not has_code(use.target):
                    problem(mod.id, f"{where}: this project has no function called {use.target} to replace")
                elif found and re.match(r"\s*static\b", game.text(found[0])[found[1]:found[2]]):
                    problem(mod.id, f"{where}: {use.target} is static in {found[0]}, so only that file can replace it")
            elif use.kind in ("hook", "hook_return"):
                found = game.definition(use.target)
                if found is None:
                    problem(mod.id, f"{where}: a hook is written around the function's C, and {use.target} has none in "
                                    "this project yet" + (": match it first, or replace it whole with RECOMP_PATCH"
                                                          if has_code(use.target) else ""))
                    continue
                target = api.signature(_head(game.text(found[0]), found[1], found[2])[0])
                if target is None or target.names is None or target.variadic:
                    problem(mod.id, f"{where}: {use.target}'s own definition can't be wrapped (it takes a variable "
                                    "number of arguments, is written K&R style, or couldn't be read)")
                elif use.kind == "hook" and sig.names is not None and len(sig.names) not in (0, len(target.names)):
                    problem(mod.id, f"{where}: {use.function} takes {len(sig.names)} arguments and {use.target} takes "
                                    f"{len(target.names)}: an entry hook takes the same arguments as the function it is on")
                elif use.kind == "hook_return" and sig.names:
                    problem(mod.id, f"{where}: a return hook takes no arguments; read the result with "
                                    "recomphook_get_return_s32() and its siblings")
            elif use.kind == "callback" and use.mod != api.RUNTIME:
                if use.mod not in ids:
                    problem(mod.id, f"{where}: {use.function} listens to an event of {use.mod}, which isn't among the "
                                    "mods being built: add it, or turn this mod off")
                elif (use.mod, use.target) not in events:
                    problem(mod.id, f"{where}: {use.mod} declares no event called {use.target}")
            elif use.kind == "import" and use.mod != api.RUNTIME:
                if use.mod not in ids:
                    problem(mod.id, f"{where}: {use.function} is imported from {use.mod}, which isn't among the mods "
                                    "being built: add it, or turn this mod off")
                elif (use.mod, use.function) not in exported:
                    problem(mod.id, f"{where}: {use.mod} exports no function called {use.function} (RECOMP_EXPORT)")
            elif use.kind == "event" and (sig.names is None or sig.variadic):
                problem(mod.id, f"{where}: the event {use.function} needs a name for each argument, and a fixed number of them")
    for name, owner in patched.items():
        for mod in mods:
            if any(use.kind in ("hook", "hook_return") and use.target == name for _, use in uses[mod.id]):
                problem(mod.id, f"{name} is replaced by {owner}, so a hook on the original would never run; "
                                "N64Recomp refuses this too")
    return problems
