"""An IDO function whose own code shows the other instruction set than the project's flags gets its own profile.

IDO `-mips1` puts a `nop` between a load and the instruction that reads it; `-mips2` never does, and has instructions
MIPS I lacks (arch/mips_profile_evidence.mips_isa: right on every one of 17,148 matched IDO functions). So a function
whose target shows one of them cannot match under the other, whatever C is written. Many N64 games default to
`-O2 -mips2` and are mostly `-mips1`: 268 of one game's 343 open functions, 10,949 open functions in 31 projects of one
home. Their drafts, saved scores, repair searches and agents all judged under a profile that could not match; judged
under the shown one, 256 of those 266 saved bests scored closer and 9 further off.

Before drafting, each open function of the project's default profile that its code refutes gets that default with the
other `-mips` flag, as its own profile (`function_compilers`): never a range or the default, never over a setting of
its own, and only where automatic compiler changes are on. It goes through `_apply_compiler_config`, which scores the
saved best again and has the draft made again. An exact match is still judged as ever.
"""
from __future__ import annotations

import copy
import logging
import time

from ..arch.mips_profile_evidence import words_of
from ..project import compiler_for, function_compiler_key
from . import opt_levels

log = logging.getLogger("decompdecomp")


def shown(cfg: dict, function) -> dict | None:
    """The profile `function`'s code shows where the project's default flags name the other instruction set, else
    None: also None under a compiler range, which somebody chose for these addresses."""
    default = cfg.get("compiler") or {}
    if default.get("cmd") or not str(default.get("toolchain") or "").startswith("ido"):
        return None
    vram, target = function["vram"], function["target"]
    if vram is None or not target or any(r["start"] <= vram < r["end"] for r in cfg.get("compiler_ranges") or []):
        return None
    flags = opt_levels.ido_isa(default["toolchain"], default.get("flags") or (), words_of(bytes(target), True))
    return None if flags is None else {"toolchain": default["toolchain"], "flags": flags}


def wanted(net, proj) -> dict[str, dict]:
    """{key: entry} of the `function_compilers` entries to add: open, unclaimed functions with no setting of their own."""
    cfg = net.cfg(proj)
    default = cfg.get("compiler") or {}
    if not str(default.get("toolchain") or "").startswith("ido") or not net.auto_adjusts(proj):
        return {}
    store = net.project_store(proj["id"])
    rows = store.all("SELECT id, name, vram, rom_offset, target FROM functions WHERE project_id=? AND status='open' "
                     "AND gone_mark IS NULL AND vram IS NOT NULL", proj["id"])
    held = {r["function_id"] for r in store.all("SELECT function_id FROM claims WHERE expires_at>?", time.time())}
    found, own = {}, cfg.get("function_compilers") or {}
    for row in rows:
        # (an entry that spells out the default is a setting of its own too: somebody put the function back on it)
        if row["id"] in held or own.keys() & {function_compiler_key(dict(row)), str(row["rom_offset"])} or compiler_for(cfg, row["vram"], row) != default:
            continue
        if profile := shown(cfg, row):
            found[function_compiler_key(dict(row))] = {"vram": row["vram"], "function": row["name"], **profile}
    return found


def apply(net, proj, progress=lambda line: None) -> int:
    """Give each such function its profile; how many got one."""
    entries = wanted(net, proj)
    if not entries:
        return 0
    cfg = copy.deepcopy(net.cfg(proj))
    cfg.setdefault("function_compilers", {}).update(entries)
    net._apply_compiler_config(proj, cfg, log=progress, preserve_matches=True)
    log.info("%s: %d functions judged under the instruction set their code shows", proj["slug"], len(entries))
    return len(entries)
