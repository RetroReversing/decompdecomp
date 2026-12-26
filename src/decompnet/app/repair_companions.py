"""Repairs that pay off only together: applied one after another to a fixed point, then judged.

A frame is right only when every word of it is. An m2c draft of an IDO function came to 71 by the greedy chain, every
row left a stack offset; six rules each remove one or two frame words or size a matrix, and scored 85, 85, 85, 71, 85,
44 on the way to `ido_sp_declaration_order`'s 0. No search that wants each step to improve takes them, and the lookahead
of one step past a worse child stops short.

So `prove_chain` and the Deep Permuter (once, before its other phases) follow each group below whose rules have a child:
the first child of its first rule that has one, again and again until none has, then every child of the group's `last` families. It does so at a step that found nothing
better, and once before a step from a score of `NEAR` or less, where the code is about right and the frame is what may be
left (that function's 71 was 0 after 12 compiles; by single steps it takes 2,469, more than a call's cap). At most `LIMIT`
sources come out, each judged like any other child: the group says what belongs together, the judge whether it helped."""
from typing import NamedTuple

LIMIT = 24
APPLICATIONS = 14
NEAR = 200


class Group(NamedTuple):
    steps: tuple[str, ...]  # applied in this order, each as often as it still makes a child
    last: tuple[str, ...]  # one more step from where they end: every child of these


GROUPS = (
    # the stack words m2c's draft adds to an IDO frame, then the order IDO lays the rest out in
    Group(('m2c_slot_copy_temp_reads', 'm2c_address_only_frame_matrix_slots', 'm2c_float_spill_copies_all_named_by_slot',
           'm2c_frame_slot_copy_alias_dropped', 'm2c_two_vtable_temps_one_local'), ('ido_sp_declaration_order',)),
    # the pool constants as their literals, then what a search wrapped around the raw reads undone. A saved best tuned on
    # `*((f32 *) 0x102B58)` is no better, or far worse, with the literals alone (145 -> 145 -> 0, 50 -> 400 -> 0)
    Group(('float_literal_global', 'double_literal_global', 'void_address_fence_strip', 'block_float_literal_inline'),
          ('block_initialised_float_literal_inline', 'condition_product_into_float_parameter',
           'literal_address_scalar_read_as_const_extern', 'fence_strip')),
)


def closures(source, options, generate, families=None, groups=GROUPS):
    """[(the families applied, joined by `+`; the source)] of every group with a child among `options` ([(family,
    child)] of `source`; None: not made yet). `generate(source) -> [(family, child)]`, asked for one family at a time
    (repair_follow): all of them take minutes on some functions; `families`: the only ones allowed, None for all."""
    from .repair_follow import generator
    of = generator(generate, 'companions')
    made = options is not None
    out, seen = [], {source, *(child for _, child in options or ())}
    for group in groups:
        steps, last = ([family for family in names if not families or family in families] for names in group)
        if made and not any(family in steps for family, _ in options):
            continue
        path, current, visited = [], source, {source}
        while len(path) < APPLICATIONS:
            for family in steps:
                children = of(current, family) if path or not made else [child for name, child in options if name == family]
                fresh = next((child for child in children if child not in visited), None)
                if fresh is not None:
                    break
            else:
                break
            path.append(family)
            current = fresh
            visited.add(current)
            if current not in seen:
                seen.add(current)
                out.append(('+'.join(path), current))
        for family in last if path else ():
            for child in of(current, family):
                if child not in seen:
                    seen.add(child)
                    out.append(('+'.join([*path, family]), child))
    # the ends first: a cap that cuts the list keeps what the group is for
    return out[::-1][:LIMIT]
