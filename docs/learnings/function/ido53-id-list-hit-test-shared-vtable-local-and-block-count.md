---
title: An N64 hit test over an id list - one scratch local shared by table pointers and a masked id, and enough basic blocks (IDO 5.3)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 351-instruction N64 function that walks a list of hit ids and asks a boss, an ally, the wing, a pool of objects, the player,
nine parts and the stage, by virtual calls, whether they own each one. Saved at 4965 under `ido-7.1` with the same flags.
The target loads `0xFFFFFF` again (`lui`/`ori`) at each use and takes fresh temporaries: 5.3 does, 7.1 never did here.
The exact source is 0 under 5.3 and 3750 under 7.1.

The source change, and the measured result before and after (scores, the judge used):

All isolated judge, `ido-5.3`, each undone alone in the exact source.

1. One scratch local holds every object's table pointer and, in the loop over the parts, the masked id
   (`temp = hits[i] & 0xFFFFFF; if (temp != part->id) { continue; }`). The masked value itself is shared with the reads around
   it and stays in another register, but the local's range goes through the loop and keeps `$v1`, so the loop's own values move
   to `$a0`-`$a3`. Without it: 240.
2. The table pointer is not in that local for the two calls whose result is stored or tested by the next statement: with the
   local there too, 490 (the boss's hit) and 485 (the stage's).
3. Enough basic blocks. The two `if (kind == 4)` are one-case switches and `if (part != 0)` is `switch (part) { case 0: break;
   default: .. }`. Any one of them written as an `if` gives 2106 and a frame of 0x48 instead of 0x80: uopt then keeps two
   addresses in registers that the target spills.
4. The loop is indexed, `do { .. hits[i] .. i++; } while (i != count);`, left by `break` or a `goto` to the return. IDO makes
   the cursor and the end pointer itself, and spills the end pointer. The same loop with a backward `goto`: 420.
5. Exactly six locals: a declared local costs its word of the frame even when it is dead or in a scope of its own.

Failed experiments that would otherwise be repeated:

- `i < count` in place of `i != count`: 5.3 does not turn the index into a cursor and an end pointer.
- A `register` or block-scoped local to save a frame word: it costs the same word.
- Adding blocks with empty statements reaches the target's allocation too, in a window of about six or seven blocks (eight
  change it again). It is how the count was found, and a sign to look for a switch, not something to submit.
- A return in each arm in place of the one exit: 895.

What is controlled evidence and what is one function:

All of it is one function, with each change undone alone. The block count as the cause of item 3 was checked with several
unrelated ways of adding blocks. The decomp-repair rules reach 0 from m2c's untouched draft (4461) in two `prove_chain.py`
stages: `m2c_virtual_calls_on_member_objects_shared_vtable` is items 1 and 2, `ido_equal_test_one_case_switch` and
`ido_nonzero_test_case_zero_default_switch` item 3, `m2c_word_cursor_end_test_as_index` and
`m2c_goto_loop_exit_arms_break_do_while` item 4.
