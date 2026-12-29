"""The repair families that match a machine draft almost for free, judged beside it in autopilot's draft stage.

Measured on a 1,931-function N64 game's Deep Permuter run: 59 functions were matched by these families, each in a few
seconds of search (an MMIO register read written through `volatile` took 4 s for 11 matches), after 490 failed attempts
by autopilot and agents that never tried them. Autopilot's draft stage judged only the raw m2c draft and a short list of
alternatives; the full repair pass (`draft_repairs.variants`) only ran later, in the permuter. A function that one of these
families matches therefore waited for an agent's turns first.

Only the families whose results were cheap and exact are here, each gated by the evidence its module already reads (the
target's assembly, the declared types), so a draft that doesn't show the shape costs nothing. At most MAX_CANDIDATES
extra compiles per function; the raw draft is still tried first and stays the stored seed. `linked_switch_empty_arm` is
not here: it works from a compiled jump table's differences, so it can only run after a compile (the Deep Permuter's
diff-gated step).

m2c also splits a record in the frame into loose scalars when the function hands a callee only its address: the
compiler then drops the stores nothing reads, and the draft is far from the target. The library's
`addressed_frame_record` joins one record per child, which alone leaves a function with several of them far off, so here
they are joined one after another, lowest slot first, each step its own candidate (at most FRAME_RECORDS, beyond
MAX_CANDIDATES; none where the draft passes no such address). A 791-instruction N64 function with five: 54435 with
m2c's draft, 28400 with the best single record, 23758 with the first four.

A wrapper's draft often differs only in its signature, which the target settles: a Thumb epilogue `pop {r1}; bx r1`
keeps r0, so the function returns its last call's result where m2c wrote `void`, and a target that reads r1 and never r0
has an unread first parameter m2c left out. Both repairs existed and only the later search ran them, so a game's dozens
of such wrappers sat at 10-15 until agents matched them one at a time.

A target jump table that sends several entries to one place is the other gate (`_table_copies`): m2c stacks those case
labels over one body, where the game wrote the body per label. The stage is the only automatic lane that returns to an
open function after a library update, and without it a function with 400 recorded trials, all from before
`case_label_copies` existed, never kept that step (2655 -> 800, exact with `symbol_run_pointer` on top). The tables come
from `switch_tables.read`, which reads MIPS ROM games only, so other consoles get nothing here yet (ROADMAP.md).
"""
import re

from decomprepair import (
    case_label_copies,
    frame_padding_repairs,
    global_array_repairs,
    guard_shape_repairs,
    leaf_frame_repairs,
    m2c_field_record_view,
    mmio_repairs,
    stack_object_size_repairs,
    stack_run_array_repairs,
    symbol_run_pointer,
    symbol_width_repairs,
    target_call_arity_repairs,
    unknown_symbol_offset_repairs,
)

from . import library_registry

# Project setting (`cheap_draft_repairs`, default on): off leaves autopilot's draft stage as it was.
SETTING = 'cheap_draft_repairs'
MAX_CANDIDATES = 8  # extra compiles per function for the families, the most they may cost
FRAME_RECORDS = 5  # and for the frame's records, joined one after another (module docstring)
_RECORD = re.compile(r'\bSp([0-9A-F]+)Record\b')
# Declared (registry) repairs that belong here, by module name.
DECLARED = ('rule:abs_idiom', 'loop_argument_inline',  # a JSON rule's module is named `rule:<id>`
            # GBA (agbcc) drafts one child from exact, each gated on the target's instructions: a table at a literal
            # address, a stack halfword store, a literal argument after the first, a u16 callee in a product, and a
            # stored call result read back. A simple game's small functions sat at 20-265 until agents took them.
            'rule:thumb_literal_table_address_as_extern_element', 'rule:thumb_stack_halfword_literal_store_through_cast',
            'rule:thumb_literal_arguments_through_inline_wrapper',
            'rule:thumb_halfword_product_callee_returns_halfword', 'rule:stored_local_read_from_its_place')
# Thumb rules that turn a `void` draft into one returning what the target leaves in r0 (each gated on `pop {r1}; bx r1`)
RETURNS = ('rule:thumb_void_tail_call_returned', 'rule:thumb_void_returns_call_result',
           'rule:thumb_void_returns_last_calls', 'rule:thumb_void_pops_r1_returns_word')


def _leaf_frame(source, name, asm):
    """The unused local on the draft, and on its record view. A draft reading untyped fields through `void *` often
    matches only as the record view, which the stage judges as its own candidate: each step alone left a 21-instruction
    leaf open (320 and 210), both together were exact."""
    def framed(text):
        return [child for child in leaf_frame_repairs.variants(text, name, asm) if child[0] == leaf_frame_repairs.FRAME]
    out = framed(source)
    for view, viewed in m2c_field_record_view.variants(source, name)[:1]:  # the view autopilot itself judges
        out += [(f'{view}+{family}', text) for family, text in framed(viewed)]
    return out


def _stages(source, name, arch, asm, header):
    """(family, call) in the order of how often they matched per second of search."""
    yield 'mmio_address', lambda: mmio_repairs.variants(source, name, arch)
    # A leaf whose frame is never stored to had an unused local, which m2c drops. A function whose compiler changed was
    # redrafted, judged as an empty body (200) and left open, with this one child exact.
    yield leaf_frame_repairs.FRAME, lambda: _leaf_frame(source, name, asm)
    yield 'inferred_frame_reservation', lambda: frame_padding_repairs.variants(source, name, asm)
    yield 'symbol_access_width', lambda: symbol_width_repairs.variants(source, name, asm)
    yield 'stack_run_array', lambda: stack_run_array_repairs.variants(source, name, asm)
    yield 'unknown_symbol_offsets', lambda: unknown_symbol_offset_repairs.variants(source, name, header)
    yield 'stack_object_size', lambda: stack_object_size_repairs.variants(source, name, asm)
    yield 'global_table_index', lambda: global_array_repairs.variants(source, name)
    yield 'guard_shape', lambda: guard_shape_repairs.variants(source, name)
    yield 'target_call_arity', lambda: target_call_arity_repairs.variants(source, name, asm)


def _declared(source, name, arch, asm, header, flags, modules=DECLARED):
    from decomprepair import registry
    context = library_registry.draft_context(source, name, header, arch, asm, flags)
    # the pinned library's own rules are not the package's: `registry.run` raises for one only the library has
    library = {repair.module for repair in library_registry.library_rules()}
    for repair in library_registry.runnable('draft', arch):
        if repair.module in modules:
            run = library_registry.run_rule if repair.module in library else registry.run
            yield repair.module, lambda repair=repair, run=run: run(repair.module, **repair.arguments(context))


def _unread_first(source, name, asm, header):
    """The draft with the unread first parameter the target's registers show, or []. The module's other places for a
    parameter are guesses, left to the search.

    The pinned library's own module (`run_rule`): the Python package's copy of this repair is older and only appends
    parameters, so calling it never put one first."""
    leading = re.compile(rf'\b{re.escape(name)}\s*\(\s*s32 unused_parameter,')
    found = library_registry.run_rule('unused_parameter_insert', source=source, name=name, header=header, asm=asm)
    return [child for child in found if leading.search(child[1])][:1]


def _signature(source, name, arch, asm, header, flags):
    """The repairs a wrapper's signature needs, each alone and then together."""
    out = []
    lead = _unread_first(source, name, asm, header) if asm else []
    bases = [('', source)] + [(f'{family}+', text) for family, text in lead]
    out += lead
    for prefix, text in bases:
        for _module, call in _declared(text, name, arch, asm, header, flags, RETURNS):
            out += [(prefix + family, child) for family, child in call() or ()]
    return out


def _table_copies(draft, name, tables):
    """The draft with a body per stacked case label, then that with its last run of one symbol's accesses read through a
    block pointer (a step worth keeping, then the two together). Only for a target table with a shared destination."""
    if not any(len(set(targets)) < len(targets) for _low, targets in tables):
        return []
    copies = case_label_copies.variants(draft, name)
    if not copies:
        return []
    family, copied = copies[-1]  # every run of stacked labels copied
    out = [(family, copied)]
    pointed = symbol_run_pointer.variants(copied, name)
    if pointed:
        out.append((f'{family}+{pointed[0][0]}', pointed[0][1]))  # the first child is the last run
    return out


def _frame_records(draft, name, arch, asm, header, flags):
    """The draft with its first frame record joined, then the first two, and so on up to FRAME_RECORDS."""
    out, source = [], draft
    for _ in range(FRAME_RECORDS):
        done = set(_RECORD.findall(source))
        found = {}
        for _module, call in _declared(source, name, arch, asm, header, flags, ('addressed_frame_record',)):
            for family, child in call() or ():
                new = set(_RECORD.findall(child)) - done
                if len(new) == 1:  # (the module's first child for a record is the one without a trailing word)
                    found.setdefault(int(new.pop(), 16), (family, child))
        if not found:
            break
        family, source = found[min(found)]
        out.append((family, source))
    return out


def variants(draft: str, name: str, arch: str, asm: str = '', header: str = '', flags=(),
             tables=()) -> list[tuple[str, str]]:
    """[(family, source)] of the cheap families' changes to `draft`, each a separate candidate: at most MAX_CANDIDATES,
    then at most FRAME_RECORDS with the frame's records joined. A family that fails on unusual source is skipped: a draft
    is never lost to a rewrite."""
    asm, header = asm or '', header or ''
    out, seen = [], {draft}
    # the signature first: each is gated on registers the target shows, and a wrapper needs nothing else
    calls = [('signature', lambda: _signature(draft, name, arch, asm, header, flags)),
             (case_label_copies.FAMILY, lambda: _table_copies(draft, name, tables))]
    calls += list(_stages(draft, name, arch, asm, header))
    try:
        calls += list(_declared(draft, name, arch, asm, header, flags))
    except Exception:  # noqa: BLE001 - a registry that can't be asked costs the extras, not the draft
        pass
    try:
        joined = _frame_records(draft, name, arch, asm, header, flags)
    except Exception:  # noqa: BLE001 - as above
        joined = []
    for family, call in calls:
        try:
            found = call() or ()
        except Exception:  # noqa: BLE001 - as above
            continue
        for item in found:
            label, text = item if isinstance(item, tuple) else (family, item)
            if isinstance(text, str) and text and text not in seen:
                seen.add(text)
                out.append((label, text))
                if len(out) >= MAX_CANDIDATES:
                    break
        if len(out) >= MAX_CANDIDATES:
            break
    return out + [(family, text) for family, text in joined if text not in seen]


def enabled(cfg) -> bool:
    return bool((cfg or {}).get(SETTING, True))
