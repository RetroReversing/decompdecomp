"""A mod's manifest, `mod.toml`, with the keys and sections N64Recomp's RecompModTool reads (`[manifest]` and
`[inputs]`, and an option per `[[manifest.config_options]]`: options.py), so a mod made here builds there unchanged. Kept as a file in the mod's folder: it is what gets shared."""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass, field

from ..network import NetworkError
from . import options as mod_options

# What a mod's id may be: it names a folder, a zip and C identifiers' prefixes, and N64Recomp uses it in section names.
ID = re.compile(r"[A-Za-z][A-Za-z0-9_]{1,62}")
VERSION = re.compile(r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.\-]+)?")
# the oldest N64Recomp runtime with hooks and events, the default a new mod asks for
MINIMUM_RECOMP = "1.2.0"
TEXT_LIMIT = 4000


@dataclass
class Manifest:
    id: str
    version: str = "1.0.0"
    display_name: str = ""
    description: str = ""
    short_description: str = ""
    authors: list[str] = field(default_factory=list)
    game_id: str = ""
    minimum_recomp_version: str = MINIMUM_RECOMP
    dependencies: list[str] = field(default_factory=list)
    # [inputs]: where the recompiler's mod tool finds the built mod and the game's reference symbols
    func_reference_syms_file: str = ""
    data_reference_syms_files: list[str] = field(default_factory=list)
    # [[manifest.config_options]]: what a player can change without a rebuild
    options: tuple[mod_options.Option, ...] = ()

    def checked(self) -> "Manifest":
        """This manifest, or a NetworkError naming the field to fix."""
        if not ID.fullmatch(self.id):
            raise NetworkError("A mod's id starts with a letter and has only letters, digits and underscores "
                               f"(2 to 63 of them): {self.id!r} isn't one. Example: my_game_faster_text")
        if not VERSION.fullmatch(self.version):
            raise NetworkError(f"A mod's version is three numbers, like 1.0.0: {self.version!r} isn't")
        for dependency in self.dependencies:
            name, _, version = dependency.partition(":")
            if not ID.fullmatch(name) or (version and not VERSION.fullmatch(version)):
                raise NetworkError(f"A dependency is another mod's id, or id:version (other_mod:1.0.0): {dependency!r} isn't")
        for value in (self.display_name, self.description, self.short_description, self.game_id, *self.authors):
            if len(value) > TEXT_LIMIT:
                raise NetworkError(f"A mod's texts are at most {TEXT_LIMIT} characters each")
        return self

    def text(self) -> str:
        """mod.toml."""
        s = json.dumps  # TOML basic strings take JSON's escapes
        array = lambda values: "[" + ", ".join(s(v) for v in values) + "]"  # noqa: E731
        return "\n".join([
            "# A mod in N64Recomp's mod format, made in decompdecomp's Modding tab (docs/MODDING.md).",
            "[manifest]",
            f"id = {s(self.id)}",
            f"version = {s(self.version)}",
            f"display_name = {s(self.display_name or self.id)}",
            f"description = {s(self.description)}",
            f"short_description = {s(self.short_description)}",
            f"authors = {array(self.authors)}",
            f"game_id = {s(self.game_id)}",
            f"minimum_recomp_version = {s(self.minimum_recomp_version)}",
            f"dependencies = {array(self.dependencies)}",
            "native_libraries = []",
            "",
            "[inputs]",
            'elf_path = "build/mod.elf"',
            f"mod_filename = {s(self.id)}",
            f"func_reference_syms_file = {s(self.func_reference_syms_file)}",
            f"data_reference_syms_files = {array(self.data_reference_syms_files)}",
            "additional_files = []",
            "",
        ]) + "".join("\n" + option.toml() for option in self.options)


def parse_options(text: str) -> tuple[mod_options.Option, ...]:
    """The options in a text of `[[manifest.config_options]]` tables alone, as the tab's box has them."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise NetworkError(f"The options aren't valid TOML: {error}") from None
    manifest = data.get("manifest", {})
    if set(data) - {"manifest"} or not isinstance(manifest, dict) or set(manifest) - {"config_options"}:
        raise NetworkError("Options are written as [[manifest.config_options]] tables, and nothing else goes here")
    return mod_options.parse(manifest.get("config_options", []))


def parse(text: str) -> Manifest:
    """The manifest in a mod.toml (one made here, or by hand for N64Recomp). Keys this app doesn't use are dropped."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise NetworkError(f"mod.toml isn't valid TOML: {error}") from None
    manifest, inputs = data.get("manifest"), data.get("inputs") or {}
    if not isinstance(manifest, dict) or not isinstance(inputs, dict):
        raise NetworkError("mod.toml has no [manifest] section: it isn't a mod's manifest")

    def one(table, key, default=""):
        value = table.get(key, default)
        if not isinstance(value, str):
            raise NetworkError(f"mod.toml: {key} must be text")
        return value

    def many(table, key):
        value = table.get(key, [])
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise NetworkError(f"mod.toml: {key} must be a list of texts")
        return list(value)

    return Manifest(
        id=one(manifest, "id"), version=one(manifest, "version", "1.0.0"), display_name=one(manifest, "display_name"),
        description=one(manifest, "description"), short_description=one(manifest, "short_description"),
        authors=many(manifest, "authors"), game_id=one(manifest, "game_id"),
        minimum_recomp_version=one(manifest, "minimum_recomp_version", MINIMUM_RECOMP),
        dependencies=many(manifest, "dependencies"),
        func_reference_syms_file=one(inputs, "func_reference_syms_file"),
        data_reference_syms_files=many(inputs, "data_reference_syms_files"),
        options=mod_options.parse(manifest.get("config_options", []))).checked()
