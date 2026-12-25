---
title: gzip's inflate_codes under SN GCC 2.8.1 is the published source, macros as one-shot blocks
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

gzip 1.2.4's `inflate_codes` (358 instructions, frame 0x40), sn-n64-281 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp64` (`-mfp32` is exact too). In the target: a code compared with 0x11, 99 and 16, `andi 0x7fff` on the
window position, `srlv`/`subu` pairs for the dropped bits. m2c drafts it as gotos (31766); the best saved C was 10520,
with an unset copy count's scaffolding and a flush through the wrong global.

The source change, and the measured result before and after (scores, `fast_judge.py`, confirmed by submission):

The published source typed in with a sibling's `NEEDBITS` was 13400; `DUMPBITS` as `do { b >>= n; k -= n; } while (0);`
4245; the clamp as statements (`d &= 0x7FFF; e = 0x8000 - (d > w ? d : w); if (e > n) e = n; n -= e;`) and the flush
as `do { copy(out, window, 0x8000); out += w; } while (0);` 0. The nested assignment of the published clamp keeps 695.

From m2c's draft, the same edits one after another, and what the exact source scores without each:

- table walks as `if ((e = t->e) > 16) do { if (e == 99) return 7; ... } while ((e = ...) > 16);`, not `goto`
  (17215 -> 4925); `return` in place, not a result local (2035 at an earlier step)
- the refill's counter tested before its step, `count-- > 0` (5095 without; m2c's comma form is a wrong program too)
- the flush's one-shot block (2305 without), the drops' (1360 without)
- the write back of `w`, `b` and `k` after the loop, through `break` (1365 without): inside the loop their extra
  weight moves `$s2`/`$s3`
- a word local for the refilled byte, one per refill (600 as `u8`; one local shared by all refills 1830)
- `d &= 0x7FFF` at the head of the copy loop only, not before the loop and at its end as m2c has it (205 without)
- the distance's mask read before the drop: joining m2c's three bit-buffer locals into one without moving that line
  up is a wrong program, and cost 1280 as two swapped registers

Without effect: records or byte offsets for the table entries, `--e` or `e -= 1`, the window as subscripts or pointers.

Failed experiments that would otherwise be repeated:

Thirty-one combinations of neutral spellings at the 1280 plateau. A dump of the flow pass beside the exact source's
showed the two moved instructions at once: when only a register pair is left, compare the instruction order first.

What is controlled evidence and what is one function:

The edits were each removed again from the exact source; one function. decomp-repair
`gzip_inflate_codes_published_shape` writes it from the draft in one child (31766 -> 0), `loop_tail_mask_at_head` is
the mask step (205 -> 0); `bit_buffer_drop_fenced` and `comma_postdec_test_fold` were there already.
