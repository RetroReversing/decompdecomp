---
title: A panel set-up's m2c draft: iterator slots, an argument lost because `$a0` was a load's base, and a comparison whose right side is read first (4654 -> 0)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp32
evidence: verified
date: 2026-12-25
---

A 119-instruction N64 function (SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32`) that relinks
a list node, saves and sets a few flags in global records, makes a dozen calls and ends in an `if`/`else`. It sat at
5614 under a KMC GCC 2.7.2 profile. The target's frame is 0x58, with a pointer stored to slots 8 bytes apart at
0x18..0x40.

The source change, measured with the app's judge. The saved draft scores 4654 under the compiler above; each row adds
one edit to the row before:

- The iterator locals as two-word records, the lowest (which m2c drops) declared first and copied last: 4256.
- `lui; addiu %lo(G); addiu 8`, the addition apart from the symbol: through an inline accessor, 3846. A pointer local
  worked here too (`q = &G; head = &q->f8;`).
- Globals read at an offset as members of a record at the global's address, offsets 0 and 5 included: 3845.
- A halfword saved from a global that is then overwritten goes through an `s32` local (`lh`, not `lhu`): 3645.
- `addiu $a1, $zero, -0xA0; addu $v0, $a1, $zero; jal; sh $v0`: the stored literal is also the call's second argument: 1565.
- `addiu $a0, $v0, %lo(G); ..; lw $v1, 0x31C($a0); ..; jal f` with nothing else writing `$a0`: the call takes `&G`, which m2c
  dropped because it saw `$a0` only as the load's base: 1170.
- `lw $v1, 0x31C($a0); lw $v0, 0x394($s1); beql $v0, $v1, L`: the right side is read first, so it is a local, and the
  `beql` arm comes second: `cur = G.b; if (p->a != cur) { .. } else { .. }`: 565.
- A load the target makes after an unrelated store, written where its value is stored instead of in a temporary above
  that store: 0.

Failed experiments that would otherwise be repeated: with everything else right, the comparison as `G.b != p->a` leaves
the `beql` operands exchanged (5), and `p->a != G.b` with both read in place leaves the two loads apart (215); reusing the
halfword's `s32` local for the compared value gives 140. The same C under KMC GCC 2.7.2 stays in the thousands (6705).

What is controlled evidence and what is one function: one function. Every step above is a child of a decomp-repair rule or
family run on the row before it; the new and extended rules are in RetroReversing/decomp-repair#5583
(`symbol_base_register_argument_restored`, `equal_members_right_read_first_arms_flipped`,
`load_temporary_read_after_store`, and four extended ones).
