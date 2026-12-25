---
title: IDO 7.1 NCC emits small switch beq chains in source order with a trailing branch instead of sorting cases
kind: finding
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: controlled
date: 2026-12-21
---

What the function (or case) looked like and the exact compiler and flags:

`func_802C3344` in `aero-fighters-assaul` (N64, 73 instructions), built with
`ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712` (the project default is C
`ido-7.1` with the same flags).

In the target assembly, the 3-case `switch` on `arg0->field_4` (arms laid out in source order `12, 10, 11`) dispatches
via a linear `beq` chain in **source order** followed by an unconditional branch to the join:
- `addiu $at, $zero, 0xc; move $a0, $s0; beq $v0, $at, .L_case12`
- `addiu $at, $zero, 0xa; beq $v0, $at, .L_case10; move $a0, $s0`
- `addiu $at, $zero, 0xb; beq $v0, $at, .L_case11; move $a0, $s0`
- `b .L_join; addiu $t6, $v1, -1`

Under `ido-7.1` (C `cfe`), the exact same 3-case `switch` sorts the comparisons in ascending order (`0xa, 0xb, 0xc`) and
inverts the last comparison into a `bnel` fallthrough into the first arm (`case 12`), scoring **830**. Earlier agents
added a dummy `case 13: break;` under `ido-7.1` to suppress the `bnel` and restore `move $a0, $s0` scheduling (reaching
**360**), which still emitted sorted `0xa, 0xb, 0xc` plus an extra `addiu $at, 0xd; beql` tail.

The source change, and the measured result before and after (scores, the judge used):

All scores measured with the app's standalone judge (`fast_judge.py`) on the identical 3-case `switch` source (no dummy
`case 13: break;`), and confirmed with `compiler_experiments` + `suggest` (exact match recorded by the app):

- `ido-7.1` (project default, same flags): **830** (sorted `0xa, 0xb, 0xc` + `bnel` fallthrough)
- `ido-5.3`, `ido-6.0`, `ido-5.2` (same flags): **830** (identical sorted `0xa, 0xb, 0xc` + `bnel`)
- `ido-7.1` with dummy `case 13: break;` (saved best): **360** (sorted `0xa, 0xb, 0xc` + extra `0xd` `beql`)
- `ido-7.1-ncc` (same flags, dummy `case 13: break;` removed): **0** (byte-identical)

Diagnostic takeaway for IDO-built N64 games: when a target's small `switch` emits a linear `beq` chain in non-sorted
source order (e.g. `12, 10, 11`) with a trailing unconditional `b` rather than ascending comparisons and a `bnel`
fallthrough, probe `ido-7.1-ncc` (`edgcpfe`) before adding dummy switch cases or rewriting to `if`/`else`.

What is controlled evidence and what is one function:

The `ido-7.1-ncc` vs `ido-7.1` / `ido-5.3` / `ido-6.0` / `ido-5.2` switch dispatch difference is controlled: identical
source and flags across five IDO drivers produce score **0** under `ido-7.1-ncc` and **830** under the four C `cfe`
drivers.

Second case: thirteen sparse cases (2026-12-25)

A button-name label of the same game (83 instructions, `switch` on a button mask, cases `8, 4, 2, 1, 0x2000, 0x8000, 0x4000,
0x10, 0x20, 0x800, 0x400, 0x200, 0x100`, each setting one text pointer) had 49 attempts under `ido-7.1` with a best of
2880, all looking for `if` or `switch` spellings that keep the order. The plain `switch`, cases in the order of the tests:

- `ido-7.1` and `ido-5.3`: **4070** (labels sorted into a compare tree, `slti $at, $a3, 0x401; bnez`)
- `ido-7.1-ncc`: **0**
- m2c's ladder (`if (v != 8) { if (v != 4) { ...`) under `ido-7.1-ncc`: **3690**; `embedded_if_tree_switch`, which sorts the
  labels: **600**; decomp-repair's rule `beq_chain_ladder_source_order_switch` (#5768): **0** in one step

The same rule takes the draft of the game's ten-case craft model lookup from 3485 to 0.

How far the sign can be trusted: of the game's matched functions whose target has three or more tests on one register, not
in ascending order, ended by `b`, all four are `ido-7.1-ncc`. Two unsorted tests say nothing (two `if`s under `ido-7.1` or
`ido-5.3` give them), nor does a short sorted chain. A long one does, see the fourth case.

A draft that says `p = NULL;` does not compile under the C++ profile ("a value of type "void *" cannot be assigned"), so
no score there is not evidence against it: write `p = 0;`.

Third case: a three-case state handler that is C++ throughout (2026-12-25)

A 121-instruction state handler of the same game (`func_802C8444`, cases tested 5, 2, 7, then `b`) stood at 3415 under
`ido-7.1` after 20 sessions. Written as C++ with the cases in the order of the tests, judged with `fast_judge.py`
(`ido-7.1-ncc`, flags above), each line one more edit on the same source:

- typed records, plain member reads, virtual calls by hand through the table: **460** at the first compile. The members past
  0x7FFF come out as `addiu $v0, $a0, 0x7FFF; lh 0x15B7($v0)` at each use by themselves;
- the fade field read by an inline method, `f(p->getA()); p->part.set(p->getB() - p->getA());`: the fields' rows are exact;
- real virtual calls. A method called on a member object, `(&p->obj)->v11(m)`, is bound at compile time (a `jal`); through an
  inline getter or a cast address it goes through the table: **8**, the frame 8 bytes short;
- the setter called through the owner's own, `void setPart(f32 v) { part.set(v); }`: **0**. Each inlined method gives its `this`
  and its value a frame word, so the number of nested methods is the frame's size.

`ido-5.3-ncc` gives 0 on the same source: nothing in the function tells the two back ends apart.

What did not close the last 8 bytes: unused locals (`s32 a, b;`, `f64 t;`, `s32 pad[2];`: NCC drops them all), getters for the
state, the owner, the byte blocks and the matrix elements (no change or worse: the matrix as a class 895), a setter for the time
(8 bytes too large).
Free inline functions in place of the methods stop at 318 to 337: only a method's `this` is loaded in a register of its own.

From m2c's untouched draft (two casts from `s32` to a pointer argument put in by hand, else NCC refuses it):
`beq_chain_return_ladder_source_order_switch` 11033 -> 5960, `m2c_field_record_view` 2409, `m2c_unset_words_inside_float_matrix`
1060, `void_callee_zero_argument_every_call` 460, `cpp_field_difference_nested_setter_methods` 42,
`cpp_vtable_slot_calls_as_virtual` 0. `if_tree_switch`, which orders the arms otherwise, leaves that first step at 8035.

A six-case one of the game (`func_802F1444`, 4, 2, 1, 8, 0x10, 0x20) with block copies through `$at` scores 130 under
`ido-7.1-ncc` and **0** under `ido-5.3-ncc`, now judged and linked (the C of its notes, unchanged).

From its untouched draft, under `ido-5.3-ncc`: `m2c_frame_copy_and_header_slots_sized`,
`m2c_aligned_memcpy_record_copy`, `m2c_sp_scaled_index_word_arrays` and `m2c_unset_slot_reload_empty_arm` 18909, `beq_chain_ladder_source_order_switch` 9607, `m2c_temps_written_in_place` 6485, `double_argument_passed_twice` 5615,
`beq_chain_return_ladder_source_order_switch` twice 5325 -> 510 (the inner ladder first, then the one whose last two cases end
the function), `m2c_unknown_symbol_byte_subscript` 181, `frame_array_call_index_named` 0. The last one is a frame word: the
result of a call that indexes a frame array is a local of its own in the source.

Fourth case: eighteen sorted cases (2026-12-25)

A 229-instruction stage event handler of the same game (`func_802909F4`, cases 1, 2, 4 to 6, 8 to 0x13 and 0x2A, tested in
ascending order, then `b`) stood at 7060 under `ido-7.1`. The order says nothing here, the length does. A nine-case probe
(`-O2 -mips2 -G 0 -non_shared`):

- labels 1 to 11: `ido-7.1` a jump table (`sltiu $at, $t6, 0xb; beqz; jr`), `ido-7.1-ncc` nine `beq` in a row;
- labels 1 to 3000: `ido-7.1` a compare tree (`slti $at, $a0, 0xc9; bnez`), `ido-7.1-ncc` nine `beq` in a row.

So nine or more tests of one register in a row are C++ whatever their order. The typed source written from the target, judged
with `fast_judge.py`: **8** at the first compile under `ido-7.1-ncc` and `ido-5.3-ncc`, **6273** under both C profiles. The 8
were one frame word: `obj = slot->obj; copy(obj->mtx, m); obj->active = 1; reset(slot->obj);` with the last call written as
an inline method, `slot->obj->resetHook()`, whose `this` takes the word: **0** (both `-ncc` profiles). Both statements as
methods leave the object in `$a2` for `$v0`: 25.

From m2c's untouched draft by library steps (decomp-repair #5832): `ido_unit_as_ncc_unfolded_double` 13239 (the C draft does
not compile as C++), `embedded_if_tree_switch` 2415, `ido_byte_flag_one_store_unsigned` 373 (a `u8` store's 1 is another
constant than a halfword's, which shares the compared 1 in `$v0`), `switch_chain_empty_case_between` 13 (`case 2: break;`,
which m2c shows only as a test with no arm), then `m2c_slot_copy_temp_reads` with `m2c_address_only_frame_matrix_slots` 0
(21 and 19 alone). That exact source has no inline method: the frame word is the one pointer local both matrix arms share.

Fifth case: fall-through switches of two to four cases (2026-12-25)

A 412-instruction result-panel drawer of the same game (`func_802ED694`) stood at 760 after 59 attempts under `ido-7.1`, its notes asking for a
jump table that the target does not have. It tests a byte `2, 1, 0` and falls through from the default arm. Written from the target with plain
switches, `default: A; case 2: B; case 1: C; case 0: break;`, and nothing else unusual:

- `ido-7.1`: 800, only the switches' rows (its compares come out `1, 0, 2` or `0, 1`); with `case 0` written first: 800 too;
- `ido-7.1-ncc`, the same file and flags: **0**, and the app's judge accepted it.

So a small switch whose compares are the only rows left is a reason to change the front end before the C. The saved best could not show it: it
declares its callees `void f();`, which C++ reads as taking no arguments (`error(3229): too many arguments in function call`), so a trial of it under
the C++ profile gives no score. With those prototypes written `void f(...);` it compiles there and scores 715 (760 under `ido-7.1`).
