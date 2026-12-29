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

LIMIT = 64  # sources a call makes at most: each is one judge compile, about 0.1 s
APPLICATIONS = 14
NEAR = 200


class Group(NamedTuple):
    steps: tuple[str, ...]  # applied in this order, each as often as it still makes a child
    last: tuple[str, ...]  # one more step from where they end: every child of these
    when: tuple[str, ...] = ()  # only for a source that one of these has a child for: steps that fit nearly any source


GROUPS = (
    # the stack words m2c's draft adds to an IDO frame, then the order IDO lays the rest out in
    Group(('m2c_slot_copy_temp_reads', 'm2c_address_only_frame_matrix_slots', 'm2c_float_spill_copies_all_named_by_slot',
           'm2c_frame_slot_copy_alias_dropped', 'm2c_two_vtable_temps_one_local'), ('ido_sp_declaration_order',)),
    # the pool constants as their literals, then what a search wrapped around the raw reads undone. A saved best tuned on
    # `*((f32 *) 0x102B58)` is no better, or far worse, with the literals alone (145 -> 145 -> 0, 50 -> 400 -> 0)
    Group(('float_literal_global', 'double_literal_global', 'void_address_fence_strip', 'block_float_literal_inline'),
          ('block_initialised_float_literal_inline', 'condition_product_into_float_parameter',
           'literal_address_scalar_read_as_const_extern', 'fence_strip')),
    # a turned sprite whose saved C is full of what a search added: its scaffolding off, the corners as scalars, the
    # globals as what they are. The first steps score worse, 8298 -> 4230 at the end and 0 two single steps later
    Group(('scaffold_strip', 'one_shot_unwrap', 'rotated_corner_array_to_address_scalars', 'halfword_extern_element_word_scalar',
           'element_address_running_index_first'), ('inline_helper_global_sum_other_order', 'allocation_lever'),
          when=('rotated_corner_array_to_address_scalars',)),
    # m2c's second cursor and bound copy folded away: 20 -> 20 -> 210 -> 450, and 0 with the loads in the other order
    Group(('expanded_field_record_view', 'm2c_value_temporaries_readback', 'lockstep_pointer_fold'), ('adjacent_init_swap',),
          when=('lockstep_pointer_fold',)),
    # a run of double stores: every pool constant a literal (its load then depends on no store, so the scheduler may use the
    # target's order), the word pairs of zeros one double, the wrapper off. 958 -> 835, where no single step gained, and 0
    # two statement swaps later
    Group(('padding_int_params_between_doubles', 'double_literal_global', 'zero_word_pair_double_member'), ('one_shot_unwrap',),
          when=('zero_word_pair_double_member',)),
    # a table read through a pool constant, then a statement moved past several: the first step alone scores worse (382 ->
    # 544), and its children go 184, 84, 24. The moves are two for every statement, so LIMIT leaves room for them all
    Group(('const_extern_read_table',), ('far_statement_moves',), when=('const_extern_read_table',)),
)


def closures(source, options, generate, families=None, groups=GROUPS):
    """[(the families applied, joined by `+`; the source)] of every group with a child among `options` ([(family,
    child)] of `source`; None: not made yet). `generate(source) -> [(family, child)]`, asked only for the families that
    are followed (repair_follow): all of them take minutes on some functions; `families`: the only ones allowed, None for
    all."""
    from .repair_follow import generator
    of = generator(generate, 'companions')
    seen = {source, *(child for _, child in options or ())}
    groups = [Group(*([family for family in names if not families or family in families] for names in group))
              for group in groups if not group.when or not families or set(group.when) & set(families)]
    made = options is not None
    if not made:
        # What tells whether each group fits, in one request: most functions have a child for none of them, and a request
        # for each family read the same source, listing and diffs twelve times to find that out.
        options = of.pairs(source, {family for group in groups for family in group.when or group.steps})
    out = []
    for steps, last, when in groups:
        if not any(family in (when or steps) for family, _ in options):
            continue
        # (a group with a `when` was asked only for that: its steps now that it fits)
        first = of.pairs(source, steps) if when and not made else options
        path, current, visited = [], source, {source}
        while len(path) < APPLICATIONS:
            for family in steps:
                children = of(current, family) if path else [child for name, child in first if name == family]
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
