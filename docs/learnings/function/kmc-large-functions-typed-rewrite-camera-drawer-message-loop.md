---
title: Large m2c drafts in the thousands close with one typed rewrite; what was left was small and local
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the functions looked like: three N64 functions whose saved best was still m2c's draft, all in the thousands. Each was
written once from the target with record types, `for`/`while`/`switch` and plain `&&` conditions, then judged.

- A 589-instruction camera update, a jump table with an empty entry (`case 3: break;`): 4167 -> 3324 at the first
  compile -> 615 -> 0. The code that advances the animation was written out in all three cases; cross-jumping merged it.
- A 669-instruction scene drawer (five list loops, display-list packets through a global cursor): 4614 -> 3606 at the
  first compile -> 920 -> 580 -> 0.
- A 362-instruction message loop: 4645 on record (the saved best judged 4615 here) -> 0 at the first compile.

What was left after the first compile, and what fixed it:

- Frame slots of two address-taken scalars too high, among arrays and records: an address-taken scalar gets its slot at its first
  `&`. Declared as arrays (`s32 flags[2];`, `s32 tri[2];`) they take their place in declaration order.
- `sw $zero, 0x48($sp)` above the `lw` of the loaded member: that member's store written first, `v.y = p->ry; v.x = 0; v.z = 0;`,
  60 a site (decomp-repair rule `frame_vector_loaded_member_first`).
- `angle = ((angle & 0xFFF) - cur) & 0xFFF;` with `$v0` and `$v1` exchanged: `diff = angle & 0xFFF; cur = p->ry & 0xFFF;
  diff -= cur; angle = diff & 0xFFF;` (95 -> 0; with `angle` for `diff` 45).
- `mult $a2; mflo $a2; .. srl $a2, $a2, 12; sll $v1, $a2, 24` in a colour whose channels are scaled by one factor: `r = R; r = (r *
  dim) >> 12;` for each channel. Products written in the packet 1360, `r = (R * dim) >> 12;` 580, this 0 (rule
  `scaled_colour_channels_stepped_locals`; from the saved best it alone gives 4614 -> 2509).
- `and $v0, $v0, $s4` of a `sltiu` and a flag that is only ever 0 or 1: plain `G == 0 && flag != 0 && n == 0`, not m2c's
  `(G == 0) & flag`.
- m2c's `loop: if (A | B) { body: ..; goto loop; } if (C) goto body;` is `while (A || B || C)` (4615 -> 3450 alone; the
  existing rule `goto_loop_two_exit_tests_as_while_or` makes it).

What failed: tuning the m2c draft of the message loop by hand, and a hand rewrite that lost the pad's record copy, by an
earlier agent (10728). The copy is one assignment of a 6-byte record aligned to 2 (`lwl; lwr; lh; swl; swr; sh`).

What is controlled evidence and what is one function: the scores are the exact judge's and the app recorded all three as
matched. The colour and vector results each come from one function. That the slots follow the first `&` is the existing
finding `address-taken-scalar-slot-after-block-arrays`.
