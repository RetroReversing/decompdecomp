"""Stored assembly listings that lost their instructions, written again from the function's own bytes.

Joining functions kept only the rows of spimdisasm's listings, so a GBA or PS3 function a person joined was left with
a listing of no instruction and, in Thumb code, half its instruction count: agents read an empty function and no draft
could be made of it. Cutting a GBA function where luvdis's listing has no line, or adding one, stored a line that only
said so. The bytes the judge compares were right all along, so nothing about a match changes here.
"""

import json
import re

# a longer text has instructions; the ones that lost theirs are a label or two and a comment
SHORT = 400
_DATA = re.compile(r"^\s*(?:\w+:)?\s*\.(?:byte|2byte|4byte|h?word|short)\b", re.M)


def empty(console, row) -> bool:
    """Whether a stored function's listing has no instruction (Console.listing_instructions) and no data row either."""
    return not console.listing_instructions(row) and not _DATA.search(row["asm"] or "")


def restore(net, proj, log=print) -> int:
    """Write the listings that lost their instructions, and a joined function's instruction count, from the bytes.
    Idempotent and cheap: it runs when a project opens and on every Check again. Returns how many changed."""
    if not net.is_rom(proj) or proj["slug"] in net.links:  # (a room's host keeps the functions)
        return 0
    store, console = net.project_store(proj["id"]), net.console(proj)
    # main.functions: a longer listing is stored packed (a blob), so finding the short ones unpacks none of them
    found = [r["id"] for r in store.all(
        "SELECT id FROM main.functions WHERE project_id=? AND size>0 AND target IS NOT NULL AND vram IS NOT NULL "
        "AND rom_offset IS NOT NULL AND gone_mark IS NULL AND (asm IS NULL OR typeof(asm)='text' AND length(asm)<? "
        "OR json_extract(meta,'$.joined_from') IS NOT NULL)", proj["id"], SHORT)]
    rows = store.all("SELECT * FROM functions WHERE id IN (SELECT value FROM json_each(?))", json.dumps(found))
    fixed = 0
    for row in map(dict, rows):
        joined = "joined_from" in json.loads(row["meta"] or "{}")
        lost = empty(console, row)
        count = len(row["target"]) // console.instruction_size(row) if joined or not row["n_insns"] else row["n_insns"]
        if not lost and count == row["n_insns"]:
            continue
        asm = console.listing(row) if lost else row["asm"]
        if empty(console, {**row, "asm": asm}):
            continue  # bytes this console writes no listing for
        with store.tx() as db:
            # a draft made of the empty listing is no draft: the background drafts make it again
            fixed += db.execute("UPDATE functions SET asm=?, n_insns=?" + (", seed=NULL, seed_key=NULL" if lost else "") +
                                " WHERE id=? AND target=? AND size=?",
                                (asm, count, row["id"], row["target"], row["size"])).rowcount
    if fixed:
        net._asm_names.pop(proj["id"], None)
        net._ops.pop(proj["id"], None)
        net.bump_generation(proj["id"])
        log(f"{said(fixed)} written again from the game's bytes")
    return fixed


def said(count: int) -> str:
    return f"{count} assembly listing{'' if count == 1 else 's'} emptied by a boundary change"
