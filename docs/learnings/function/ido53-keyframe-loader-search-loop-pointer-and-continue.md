---
title: IDO 5.3 -O2 keyframe loader: three saved registers in the wrong order until the search loop reads through the other name of the record (400 -> 50 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 378-instruction N64 loader (`aero-fighters-assaul` `func_802003C0`): it walks a resource's IFF chunks and, for the
`COMM` one, reads an animation: a header, then a linked list of tracks, each with key frames and optional position,
scale and rotation arrays, then a table giving each frame its key. Recorded under `ido-7.1` with a best of 8322. The 5.3
sign is a size shifted in a fresh temporary and moved (`sll $t5, $a0, 1; or $a0, $t5, $zero; jal`).

The source change, and the measured result before and after (scores, the app's judge):

Typed C written from the target (records, subscripts, `for` loops, three flag locals) scored 1435 under ido-5.3 and 3580
under ido-7.1. Then, in this order:

| Edit | Score |
|---|---|
| the key counter's `k = 0` in the `for` header, not above the allocation (uopt moves it there itself) | 615 |
| `if (tag == K) { .. }` as `switch (tag) { case K: .. break; }` | 600 |
| the same with `default: break;` | 400 |
| the search loop's key array read through `prev`, the pointer its bound already used, not `track` (both are the same record) | 50 |
| `continue;` last in that inner loop | 0 |

```c
for (j = 0, k = 0; j < anim->frameCount; j++) {
    while (j >= prev->keyFrames[k + 1] && k + 1 < prev->keyCount) {
        k++;
        continue;
    }
    track->frameToKey[j] = k;
}
```

At 400 every row was a register: `$s1..$s3` rotated and `$v0`/`$v1` swapped. `passes.py --toolchain ido-5.3` shows
uopt's priorities: the reduced offset `k * 2` 2420, `k` 2147, `track` 1807, coloured in that order into `$s1`, `$s2`,
`$s3`, where the target has `track`, `k * 2`, `k`. Uses count ten times more a loop level, so one more or one fewer use in
the innermost loop decides it: the exact source gives `track` 2473 (47 uses for 46) and the others the same. The listing has two names for the record because `prev = track` comes just before; uopt
replaces one by the other only where no loop stands between, so the target's `lhu 6($s1)` at the loop's entry and
`lhu 6($s6)` at its bottom are one expression in the source. The `continue` gives the inner loop another block and orders
two values of equal priority (`k + 1` and the cursor).

Two more shapes the draft needs, when it is not written with records: a size passed to a call is unsigned (`count * 0xCU`,
as `sizeof` is), or it shares the register holding 12 for the signed products (1555 -> 345); and `k * 0x10` in both arms of
an `if` shares one value where one arm is `k << 4` (a subscript of a 16-byte record gives both by itself).

From m2c's untouched draft the library gets there alone: 14218 -> 10913 -> 5160 -> 3688 -> 2478 -> 1493 -> 628 -> 298 ->
80 -> 51 -> 36 -> 24, then `ido_sp_declaration_order` 0 (decomp-repair #5864's eight rules).

Failed experiments that would otherwise be repeated:

- With the array read through `track` (400): compare order, `for` for `while`, `if` around a do/while, `u32`
  flags, declaration order, array or member-array vector types all stay at 400; `u8` flags 1550, a counter of its own
  for the search loop 1424 (from the 615 source), `k < count - 1` 925.
- `while (A) { if (!B) break; k++; }`, `for (;;)` with two `break`s and `goto` loops change the loop's form: 2000 to 7135.
- The C++ front ends: 920 (ido-5.3-ncc) and 2760 (ido-7.1-ncc) at best for the 400 to 615 sources.

What is controlled evidence and what is one function:

One function. Each score is a single edit on the row above it; the priorities are the compiler's own listing for the 400
source. Why the `continue` changes the tie is read from the listing (the cursor spans three blocks, not two), not isolated.
