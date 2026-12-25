---
title: GCC 3.0 Thumb: a table pointer read once comes back in r2 when a second pointer is derived from it
kind: function
compiler: GCC 3.0 arm-elf -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

A 218-instruction loader: it clears a staging table at one literal address, decrypts records into it, and at the end tests a flag
word of the final table, `0x1000` bytes below. Under GCC 2.96 it stopped at 505 (gba-gcc296-eight-byte-array-address-priority.md).

The source change, and the result (isolated judge; the app recorded 0 for the function and for its copy in the ROM):

| Edit | score |
| --- | --- |
| the C tuned for 2.96 (peeled `while` with a second read pointer) | 1975 |
| plain `for` loops, but `p = arg0; count = *p++ & 0xFFFF;` | 2105 |
| `count = *arg0 & 0xFFFF; p = arg0 + 1;`, so the first header read stays `ldr r3, [r4, #4]` | 205 |
| `Pair *table = (Pair *)A; Pair *staging = table + 0x200;` at the top, every table access through them | 0 |

The last five rows were `ldr r2, =A; movs r3, #0x80; ldr r0, [r2, #4]; lsls r3, r3, #8; ands r0, r3`, where the 205 had the address
in `r3` and the mask after the load.

Why: `update_equiv_regs` (local-alloc.c) moves a constant that is set once and used once to just before its use, wherever the C sets it.
There it gets `r3`, the mask takes `r3` again after it, and the second scheduler cannot mix the two. A second pointer derived from
the first is another use when flow counts references (3 for 2 in `.lreg`), so the set stays at the top, the pointer lives across the calls
and gets no register, and reload makes the constant again at the load, in `r2` (`.greg`, "Reloads for insn"). How to
recognise it: one literal address in another register than ours near the end of a function that uses a second literal a round
distance away.

Failed experiments that would otherwise be repeated (all 205 unless noted):

- both addresses as literals in locals at the top; `table` at the top and `table + 0x200` written at each use;
- the final read as `volatile`, a record's member, an extern array's element, through an inline, or with the mask in a local;
- `mask = 0x8000; mask &= table[1]; return mask;` 20, but the mask is then tied to `r0`: a dead end. decomp-repair's
  `set_once_local_reuse` reaches 10 and is one too;
- about 25 single flags; `-frename-registers` puts the address in `r2` but breaks other registers.

What is controlled evidence and what is one function: the edits were judged one at a time on one function; its copy matched with the
same C. The app's `compiler_passes` and `passes.py` do not run GCC 3.0 yet: the dumps came from the pack's `cc1 -da` run by hand.
