---
title: GCC 3.0 Thumb: the offset registers of large record members rotate, so they say which arm of an if came first
kind: finding
compiler: gcc-3.0-gba -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

**Symptom.** Every instruction right, but the registers that hold member offsets past 0x7C (`movs r1, #0xee; lsls r1, r1, #1;
adds r4, r3, r1`) are one place round: `r1`, `r2` in the target where ours has `r0`, `r1`, and `r0` where ours has `r2` in another
arm. No register that holds a value differs.

**Rule.** Such an offset is a constant no Thumb `add` can encode, so it stays in the insn until reload gives it a register.
`allocate_reload_reg` (reload1.c) starts after the last register it gave (`last_spill_reg`) and goes round `r0`-`r3`, insn by insn
in the order of the *source*. `-O2` in GCC 3.0 reorders the blocks later (the `bbro` pass), so an arm that stands at the
end of the function may have been reloaded first. Read the offsets' registers in rotation order: the arm that takes the next free
register after the code above the `if` is the one written first. Then turn the `if` round.

- `if (p->index != -1) { LONG } else { SHORT }` -> `if (p->index == -1) { SHORT } else { LONG }`: 300 -> 0 (140 instructions; the short arm
  is at the function's end in both).
- `if (read(i, &e) == -1) { SHORT } else { LONG }` -> `if (read(i, &e) != -1) { LONG } else { SHORT }`: 90 -> 0 (134 instructions).

The place of the arms in the target says nothing here: only the rotation does. decomp-repair's `branch_orientation` family
makes the edit (300 -> 0 on the first case).

**Did not help:** the order of the stores inside the arms, chained assignments and a local for the index left the rotation as it
was or made the score worse (300 -> 320, 1055); a narrower return type of the callee 1280.

**Evidence.** Both functions, and a copy of each elsewhere in the same game, are exact in the app's judge. The mechanism was read in
reload1.c and in the `-da` dump's "Reloads for insn" lists.
