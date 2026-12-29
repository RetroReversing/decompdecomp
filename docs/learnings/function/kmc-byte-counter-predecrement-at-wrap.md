---
title: "A byte count run down to its wrap: --n != 0xFF, not m2c's stepped temporary (5 -> 0)"
kind: function
compiler: KMC GCC 2.7.2 (gcc-2.7.2-kmc) -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

An 85-instruction N64 table search: a `u8` count read from the table, one entry a pass, `return 0x14` when the count
wraps. One register row was left at the loop's end: the target has `move $s0, $v0; andi $v0, $v0, 0xff; bne`, ours
`move $s0, $v0; andi $v0, $s0, 0xff; bne`. The decrement in the slot of the `bne` above it is the delay-slot pass's work,
not a decrement written before that test.

The source change, and the measured result before and after (scores, the judge used):

m2c's `t = n - 1; n = t; i += 1; } while ((t & 0xFF) != 0xFF);` (`u8 t`) written `i += 1; } while (--n != 0xFF);`: 5 -> 0
(`fast_judge.py`, then the app's `compile_and_diff`). In the `.cse` dump the `u8` temporary's test is a `zero_extend` of that
temporary, which shares the counter's register; the pre-decrement's is a `zero_extend` of the fresh word difference.
decomp-repair rule `m2c_u16_temp_predec_do_while` (#8083) makes the edit.

Failed experiments that would otherwise be repeated:

- The decrement moved above the compare (from earlier notes): 15, it lands in `$a0`.
- `u16 n` with `u8 t`: 200, testing `n & 0xFF` instead: 110. `s8` for both: 205. A `u16` temporary for the first decrement,
  before the loop, with `u16 n`: 330.
- `u16` or `s16` for both `n` and `t` is exact too, as is `(--n & 0xFF) != 0xFF` on a `u16 n`, so the match does not
  prove the count's width; `u8` is the byte it is read from.

What is controlled evidence and what is one function:

One function; the two dumps differ only by this edit.
