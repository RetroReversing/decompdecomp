"""A mod's options: what a player can change without rebuilding it (docs/MODDING.md, "Options").

The declaration is N64Recomp's own (`[[manifest.config_options]]` in mod.toml: RecompModTool carries it into the built
mod, and its runtime's `parse_manifest_config_schema_option` reads it), and so are the functions a mod reads its
options with (`recomp_get_config_u32`, `_double` and `_string`, in the mod template's `recompconfig.h`), so one mod
works under a recompiled port's loader and in a native build. What each getter returns for each type is the runtime's:
an Enum is its choice's number, a Bool 0 or 1, a Number a double (cut to a whole number for `_u32`), and a String is
read only by `_string`.

What a player chose is kept in one file per project, outside every mod (`VALUES` in the mods folder), so updating,
deleting or importing a mod again keeps it. The Modding tab and the running game (consoles/n64/port_wasm/
mod_options.c) both read and write it, a line at a time. A value the option no longer accepts reads as its default,
and stays in the file in case a later version takes it again.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from ..network import NetworkError

VALUES = "_options.ini"
TYPES = ("Bool", "Enum", "Number", "String")
KINDS = {"Bool": 0, "Enum": 1, "Number": 2, "String": 3}  # (as mod_options.c numbers them)
# More than any mod's settings page has, and within what the port's menu lists.
MOST, CHOICES, TEXT_BYTES = 64, 32, 255
# An id is a key in the C, in the values file and in a page; N64Recomp takes any text there.
ID = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.\- ]{0,62}")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_KEYS = {"id", "name", "description", "type", "default", "options", "min", "max", "step", "precision", "percent",
         "hidden_from", "disabled_from"}
# The template's include/recompconfig.h (CC0), the part that reads options, for a mod that doesn't carry its own.
HEADER = "recompconfig.h"
HEADER_TEXT = """\
#ifndef __RECOMPCONFIG_H__
#define __RECOMPCONFIG_H__

#include "modding.h"

// Reads a config value of the specified type and name for the mod that called these functions.
// These correspond to the config schema provided in the mod's manifest.
RECOMP_IMPORT("*", unsigned long recomp_get_config_u32(const char* key));
RECOMP_IMPORT("*", double recomp_get_config_double(const char* key));
RECOMP_IMPORT("*", char* recomp_get_config_string(const char* key));

// Frees a value returned by `recomp_get_config_string`. MUST be called to prevent a memory leak.
RECOMP_IMPORT("*", void recomp_free_config_string(char* str));

#endif
"""


@dataclass(frozen=True)
class Option:
    """One declared option. `default` is a bool, a choice's text, a number or a text, by `type`. `extra` keeps what
    only a menu reads (`hidden_from`, `disabled_from`), as written."""
    id: str
    name: str
    type: str
    default: bool | str | float = False
    description: str = ""
    choices: tuple[str, ...] = ()
    min: float = 0.0
    max: float = 0.0
    step: float = 0.0
    precision: int = 0
    percent: bool = False
    extra: dict = field(default_factory=dict, hash=False)

    def accepts(self, value) -> bool:
        if self.type == "Bool":
            return isinstance(value, bool)
        if self.type == "Enum":
            return value in self.choices
        if self.type == "String":
            return isinstance(value, str) and len(value.encode("utf-8")) <= TEXT_BYTES and not _CONTROL.search(value)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            return False
        if value == self.default:
            return True
        if not self.min <= value <= self.max:
            return False
        steps = (value - self.min) / self.step if self.step else 0
        return value == self.max or abs(steps - round(steps)) < 1e-6

    def text(self, value) -> str:
        """The value as the values file has it."""
        if self.type == "Bool":
            return "true" if value else "false"
        return repr(float(value)).removesuffix(".0") if self.type == "Number" else value

    def value(self, text: str | None):
        """The value a line of the file holds, or None when it isn't one this option accepts."""
        value = text
        if self.type == "Bool":
            value = {"true": True, "false": False}.get(text or "")
        elif self.type == "Number":
            try:
                value = float(text or "")
            except ValueError:
                return None
        return value if value is not None and self.accepts(value) else None

    def toml(self) -> str:
        lines = ["[[manifest.config_options]]", f"id = {_toml(self.id)}", f"name = {_toml(self.name)}",
                 f"description = {_toml(self.description)}", f"type = {_toml(self.type)}"]
        if self.type == "Enum":
            lines.append(f"options = {_toml(list(self.choices))}")
        if self.type == "Number":
            lines += [f"{key} = {_toml(getattr(self, key))}" for key in ("min", "max", "step", "precision", "percent")]
        lines.append(f"default = {_toml(self.default)}")
        lines += [f"{key} = {_toml(value)}" for key, value in self.extra.items()]
        return "\n".join(lines) + "\n"

    def view(self) -> dict:
        """For the page."""
        return {"id": self.id, "name": self.name, "type": self.type, "description": self.description,
                "default": self.default, "choices": list(self.choices), "min": self.min, "max": self.max,
                "step": self.step, "precision": self.precision, "percent": self.percent, **self.extra}


def _toml(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value).removesuffix(".0")
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(_toml(v) for v in value) + "]"
    if isinstance(value, dict):
        return "{ " + ", ".join(f"{json.dumps(k)} = {_toml(v)}" for k, v in value.items()) + " }"
    return json.dumps(value, ensure_ascii=False)  # (TOML takes JSON's escapes, but not its surrogate pairs)


def _plain(value) -> bool:
    if isinstance(value, dict):
        return all(isinstance(k, str) and _plain(v) for k, v in value.items())
    return all(_plain(v) for v in value) if isinstance(value, list) else isinstance(value, (str, bool, int, float))


def parse(tables) -> tuple[Option, ...]:
    """The options in a manifest's `config_options`, or a NetworkError naming the option and what to fix. Stricter
    than N64Recomp where it would accept an option no player could use (a Number with no range)."""
    if not isinstance(tables, list) or not all(isinstance(t, dict) for t in tables):
        raise NetworkError("A mod's options are [[manifest.config_options]] tables, one per option")
    if len(tables) > MOST:
        raise NetworkError(f"A mod has at most {MOST} options")
    out: list[Option] = []
    for at, table in enumerate(tables, 1):
        option = _option(table, f"Option {table.get('id') or at}")
        if any(o.id == option.id for o in out):
            raise NetworkError(f"Two options are called {option.id}: each has an id of its own")
        out.append(option)
    return tuple(out)


def _option(table: dict, where: str) -> Option:
    def fail(why):
        raise NetworkError(f"{where}: {why}")

    if unknown := sorted(set(table) - _KEYS):
        fail(f"{unknown[0]} isn't one of an option's keys ({', '.join(sorted(_KEYS))})")
    for key in ("id", "name", "type"):
        if not isinstance(table.get(key), str) or not table[key].strip():
            fail(f"it needs {'an id' if key == 'id' else f'a {key}'}, as text")
    kind, description = table["type"], table.get("description", "")
    if not ID.fullmatch(table["id"]):
        fail("an id is up to 63 letters, digits, spaces and _ . -, starting with a letter, a digit or _")
    if kind not in TYPES:
        fail(f"its type is {', '.join(TYPES[:-1])} or {TYPES[-1]}, not {kind!r}")
    if not isinstance(description, str) or len(description) > 2000:
        fail("its description is a text of at most 2,000 characters")
    if len(table["name"]) > 80 or _CONTROL.search(table["name"]):
        fail("its name is one line of at most 80 characters")
    given = {"id": table["id"], "name": table["name"], "type": kind, "description": description,
             "extra": {k: table[k] for k in ("hidden_from", "disabled_from") if k in table}}
    if not _plain(given["extra"]):
        fail("hidden_from and disabled_from are { id = \"other_option\", matches = … }")
    if kind == "Bool":
        option = Option(**given, default=table.get("default", False))
        if not option.accepts(option.default):
            fail("a Bool's default is true or false")
    elif kind == "Enum":
        choices = table.get("options")
        if (not isinstance(choices, list) or not 1 <= len(choices) <= CHOICES
                or not all(isinstance(c, str) and c and len(c.encode("utf-8")) <= 80 and not _CONTROL.search(c)
                           for c in choices)):
            fail(f"an Enum lists its choices: options = [\"First\", \"Second\"], at most {CHOICES}")
        folded = [c.casefold() for c in choices]  # (N64Recomp looks a choice up whatever its case)
        if len(set(folded)) != len(folded):
            fail("two of its choices are the same")
        default = table.get("default", choices[0])
        if not isinstance(default, str) or default.casefold() not in folded:
            fail(f"its default is one of its choices ({', '.join(choices)}), not {default!r}")
        option = Option(**given, choices=tuple(choices), default=choices[folded.index(default.casefold())])
    elif kind == "Number":
        numbers = {}
        for key, missing in (("min", None), ("max", None), ("step", 0.0), ("default", None)):
            value = table.get(key, missing)
            if value is None and key == "default":
                value = min(max(0.0, numbers["min"]), numbers["max"])
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                fail(f"a Number needs {key}, a number" if value is None else f"{key} is a number")
            numbers[key] = float(value)
        precision, percent = table.get("precision", 0), table.get("percent", False)
        if isinstance(precision, bool) or not isinstance(precision, int) or not 0 <= precision <= 9:
            fail("precision is how many decimals are shown, 0 to 9")
        if not isinstance(percent, bool):
            fail("percent is true or false")
        if numbers["min"] >= numbers["max"] or numbers["step"] < 0:
            fail("its min is below its max, and its step isn't negative")
        if not numbers["min"] <= numbers["default"] <= numbers["max"]:
            fail(f"its default ({_toml(numbers['default'])}) is between its min and max")
        option = Option(**given, **numbers, precision=precision, percent=percent)
    else:
        option = Option(**given, default=table.get("default", ""))
        if not option.accepts(option.default):
            fail(f"a String's default is one line of at most {TEXT_BYTES} bytes")
    return option


# --- what a player chose

def line_key(mod_id: str, option_id: str) -> str:
    """How an option's line starts in the values file, and what the C asks the host for it by (neither id can hold
    a `/` or a `=`)."""
    return f"{mod_id}/{option_id}="


def saved(root: Path) -> dict[str, str]:
    """The values file's lines, {"mod/option=": the value's text}; the last of two for one option counts."""
    try:
        text = (Path(root) / VALUES).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    out = {}
    for line in text.split("\n"):
        key, equals, value = line.rstrip("\r").partition("=")
        if equals and "/" in key and not key.startswith("#"):
            out[key + "="] = value
    return out


def values(root: Path, mod_id: str, options) -> dict:
    """{option id: its value now}: the player's where the option accepts it, else its default."""
    lines, out = saved(root), {}
    for option in options:
        value = option.value(lines.get(line_key(mod_id, option.id)))
        out[option.id] = option.default if value is None else value
    return out


def choose(root: Path, mod_id: str, option: Option, value) -> None:
    """Keep the player's value (None: back to the default, and no line)."""
    if value is not None:
        if option.type == "Number" and isinstance(value, int) and not isinstance(value, bool):
            value = float(value)
        if not option.accepts(value):
            raise NetworkError(f"{option.name}: " + {
                "Bool": "it is on or off", "Enum": f"choose one of {', '.join(option.choices)}",
                "Number": f"a number from {_toml(option.min)} to {_toml(option.max)}"
                          + (f", in steps of {_toml(option.step)}" if option.step else ""),
                "String": f"one line of at most {TEXT_BYTES} bytes"}[option.type])
    lines, key = saved(root), line_key(mod_id, option.id)
    if value is None:
        lines.pop(key, None)
    else:
        lines[key] = option.text(value)
    target = Path(root) / VALUES
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".app.tmp")  # (the running game writes its own .tmp)
    temporary.write_text("# What you chose for this project's mods' options (docs/MODDING.md). One line each: mod/option=value\n"
                         + "".join(f"{k}{v}\n" for k, v in lines.items()), encoding="utf-8")
    temporary.replace(target)


def rows(mods) -> str:
    """What the running game reads the options from (mod_options.c, PORT_MOD_OPTIONS): one line per option, its parts
    apart by tabs, an Enum's choices last. `mods`: [(id, name, options)]."""
    clean = lambda text: " ".join(_CONTROL.sub(" ", text).split())  # noqa: E731
    out = []
    for mod_id, name, options in mods:
        for o in options:
            out.append("\t".join([line_key(mod_id, o.id), mod_id, clean(name), o.id, clean(o.name), str(KINDS[o.type]),
                                  o.text(o.default), repr(o.min), repr(o.max), repr(o.step), str(o.precision),
                                  str(int(o.percent)), clean(o.description)[:400], *o.choices]))
    return "".join(line + "\n" for line in out)
