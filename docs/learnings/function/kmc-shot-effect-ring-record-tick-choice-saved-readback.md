---
title: "A shot effect from its caller's records: a ring and its counters as one record, a count times a tick choice, a value saved after its store (KMC GCC 2.7.2)"
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 1061-instruction N64 function that places a gun shot's trace, smoke, sparks and bullet hole: a ladder on the weapon id, a
turn of a point by an object's angle written three times, two short loops that start sprites, and two rings of hit records.
The saved best (56021) was m2c's draft. Written once from the target with the records and prototypes of its matched caller
and callees, it was 18649 at the first compile and exact four edits later.

Edits, each on top of the last (the app's judge):

1. Each ring of 16-byte records and the two halfwords after it as one record, `struct { Hit e[50]; s16 n; s16 next; }`, not an
   array and two globals. The index is then loaded again after every store (`lh $v0, 0($a0); sll; lui $at; addu; sh`)
   -> 9355.
2. The ring's append written out at its two places (a macro) instead of a `static inline` helper. The helper names the
   index through `%hi`/`%lo` at every access and tests with `bne`; written out, its address stays in `$a0` and the wrap is
   `beql; sh $zero` in the slot -> 3645.
3. `n * (D ? 6 : 5)` for a count in 50ths or 60ths of a second, not `D ? n * 6 : n * 5`. fold multiplies both arms out
   again but evaluates the count first: one `sll; sra` before the branch instead of one in each arm. With a literal count
   it is the same two constants -> 1175.
4. A coordinate saved for the second loop: `pos.z = E; .. z = pos.z;`, not `z = E; pos.z = z;`. The value is computed in the
   store's scratch register and copied after (`addiu $v0; sh $v0; .. addu $fp, $v0, $zero`). A byte of a stack object cleared
   after its position, not before -> 650.
5. The second loop's restore below the other coordinate: `pos.x = ..; pos.z = z;` -> 0. An `s32` for `z` is 595.

Tried and worse for edit 3, each on the 3645 source: a `static inline s16` helper with the pick as a conditional 5351, with
two returns 9281, returning `s32` 6981. A helper computes its result before the other stack arguments are stored; the target
stores them in order between the two picks.

`a > 0.0f` written straight in the call's arguments gives m2c's `f = 1; if (!(a > 0.0f)) { f = 0; }`; as two locals shared by
the seven calls it is 9610.

From the draft: scalars that m2c declares after an address-passed slot (`sp48`, then `sp4A`..`sp54`) are members of the
record the callee takes. m2c never reads three of them, so a compile deletes the block that computes them.

Controlled: put back one at a time on the matched source, the library closes 1 (`global_scalar_record`, then
`reread_scalar_record`: 15006 -> 0), 2 (`static_helper_opened`: 5560 -> 0), 5 (`independent_statement_swap`: 650 -> 0) and the
cleared byte (`identical_statement_comove`: 60 -> 0) alone. The others had no family: decomp-repair #7492's rules
`count_products_as_count_times_choice` (2560 -> 0), `saved_value_read_back_from_frame_member` (505 -> 0) and
`m2c_float_flag_pair_as_call_arguments` (9610 -> 0). The draft itself still stops at 40058. One function.
