---
title: two halfwords tested as one word, an unsigned range test and arm order in a tally (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function looked like: a 123-instruction N64 routine that sets a result halfword, tallies the set bits of two
`s16` masks over ten loop passes (`srav`, `beql`/`bnel` with the increment in the slot) and ends in shared voice-call
tails. Profile: `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. Best saved m2c draft with
fences: 1495.

The source change, measured with the app's judge: a plain typed rewrite (records for the two objects, the global
record's members read directly, `for` over the ten bits) was 2610 with a hoisted pointer local and 1750 -> 0 after the
edits below. Each row is what reverting that one edit from the exact source scores.

- `lw` of two adjacent `s16` members before `beqz`, then `lh` of each: `*(s32 *)&obj->a != 0`. Reverted to
  `obj->a || obj->b` (two `lh` tests): 910.
- `addiu -2; andi 0xffff; sltiu 3` on an `s16` counter: `(u16)(n - 2) < 3`. Reverted to `n >= 2 && n <= 4`
  (`sll`/`sra`, two `slti`): 1100.
- One branch ending `bnez` to the other call's tail, then `j` into the last branch's `state = -1; call();`:
  `if (v < 2) { play(); } else { state = -1; alt(); }`. With the arms the other way round: 950.
- The global record's members read by name, not through a `T *g = &record;` local. With the local: 1510 (the pointer
  takes another saved register and every use goes through it).

What is controlled evidence and what is one function: the four reverts are controlled, on this one function.

Library coverage: from the source with one edit reverted, `prove_chain` reaches 0 by itself for the arm order
(`branch_orientation`) and the hoisted record pointer (`symbol_alias_array`). The range test is the new rule
`halfword_range_unsigned` (1100 -> 0, needs the next pin); the two-halfword word test is on the repair list.
