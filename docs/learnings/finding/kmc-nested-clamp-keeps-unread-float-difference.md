---
title: A nested clamp that jump2 deletes keeps an unread float difference (KMC GCC 2.7.2)
kind: finding
compiler: KMC GCC 2.7.2 -O2 -g (-G0 -mips3 -mgp32 -mfp32)
evidence: verified
date: 2026-12-24
---

## What the target showed

A function of about 370 instructions (an N64 game, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2 -g`) loads two float
globals and subtracts them (`lwc1 $f0; lwc1 $f2; sub.s $f4, $f0, $f2`) before its `for` loop's `blez` guard. Nothing
ever reads `$f4`.

## The source that gives it

```c
prev = -1;
range = maxY - minY;
if (range > 0.0f) {
    if (range < 1.0f) {
        range = 1.0f;
    }
}
for (i = 0; i < count; i++) { ... }
```

flow keeps the subtraction because the compares read `range`; the clamp's store is dead, so jump2 later deletes the
emptied branches and their compares, and the loads and the `sub.s` stay. The app's judge: byte-identical.

## Measured, the same function

- Nothing reading `range`: flow deletes the loads and the `sub.s` (score 1285).
- One compare with a dead body (`range < 0.0f`, `== 0.0f`, `!= range`), no explicit guard: the `sub.s` goes too.
- The same compare inside an explicit `if (count > 0)`: it stays, but the count load is scheduled early (280 to 785).
- `range < 0.0f` then `range > 255.0f` as `if`/`else if`, or the nested clamp: 180, only `addiu -1` out of place.
- The nested clamp with `prev = -1;` above it: 0.

The match also declares an unread `f32 unused[4]`, which sizes the frame as the target's.

## What is controlled evidence and what is one function

One function; each edit was judged alone. The mechanism (flow keeping what a compare reads, jump2's
`delete_computation`) is inferred from the pass dumps and the compiler's source.
