---
title: GBA GCC 3.0: a cursor's read keeps the cursor's register only when its last use lies past cse's block
kind: finding
compiler: GCC 3.0 arm-elf -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a loader reads a header at a fixed offset of a
global buffer whose address already sits in a saved register, steps the cursor, then walks variable-length records. The
target has `adds r0, r5, #0; adds r0, #H; ldrh r3, [r0]; ..; adds r0, #4`; ours had `ldrh r3, [r5, #H]` and
`adds r0, r5, #0; adds r0, #H+4`, with an extra saved register for the next address.

The rule: `make_regs_eqv` in cse.c makes the newer of two equal registers the canonical one only when its last use lies
past the stretch cse is working through. Otherwise `p = BUF` leaves the buffer's register canonical and
`find_best_addr` rewrites `*p` and `p += 4` as offsets from it (both cost 1 on Thumb, and the longer form wins). No
spelling of the read changes that: a `u16`, `s16`, `volatile`, bit-field or struct read, an inline reader and a
post-increment all compiled to the folded load.

The source change, and the measured result before and after (scores, the judge used; isolated judge, then the app):

- `p = BUF; p += H; .. *(u16 *)p ..; p += 4; if (E != -1) { q = p; for (..) .. w = q; .. } else { .. }`: 1970.
- The walked cursor written back after the loop, `p = q; w = p;`: 1970 alone.
- The arms the other way round, `if (E == -1) { .. } else { .. }`: 1935 alone.
- Both: 0, recorded as a match. The arm with p's last use now comes last, past the block cse follows into the first arm.

Failed experiments that would otherwise be repeated:

- Setting another variable over the buffer pointer before the read (`w = BUF; p = w + H; w = (u8 *)&G->field;`) also
  stops the fold, but gives the cursor the wrong register: 745, then 485, and 235 at best. A trap: it looks like progress.
- `-fno-gcse` (2510), `-fno-rerun-cse-after-loop` (1780), `-fno-expensive-optimizations` (2050): not the profile.
- The walk moved into an inline function: its locals are set once, combine merges the signed halfword load into `ldrh`,
  and the loop's `ldrsh; lsls #16; lsrs #14` is lost (2970).

Two smaller ones on the same compiler. In a run of stores through a literal pool pointer, `T *q = D;` before the block's first
store makes the pointer conflict with the state pointer, which then moves from `r1` to a saved register, as in the target
(745 -> 485). And a literal tested against both ends of a range, `if (!(K > lo && K < hi))`, is one register and the first
operand of both compares only when a local holds it: `a = K; if (!(a > lo && a < hi))` (4241 -> 0 on a boot routine).

What is controlled evidence and what is one function: the scores are one function's each, with every edit judged alone and
together. The cse rule is read from the compiler's source and agrees with the dumps. decomp-repair has both edits as
`thumb_scanned_cursor_kept_and_arms_swapped` and `thumb_literal_between_bounds_local` (#5921).
