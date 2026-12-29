---
title: A candidate's statics must sit as the game's do; a thread's stack end is the stack's own symbol
kind: finding
compiler: gcc-2.7.2-kmc, ido-5.3, ido-7.1
evidence: controlled
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags: 26 matches that placed each datum of a
writable section on its own, rematched after the judge required one address per section (N64; each function's own
profile).

The source change, and the measured result before and after (scores, the judge used):
- Function statics named after game globals, in another order (`gcc` and IDO): declare them in the game's address order,
  with a `static u8 pad_bss[N];` first when the first one is not on the section's alignment (N = address % 8). 1 -> 0
  on six twin callback dispatchers and, with only the two adjacent floats static, on one IDO function (externs alone:
  140, the two loads in the wrong order).
- libultra `osCreatePiManager` passing `(char *) &first_static + 0x2C400` as the thread's stack: the stack is its own
  array below the event queue, `&D_<queue - 0x1000>[0x200]` (`extern unsigned long long D_X[];`). 1 -> 0 on four games.
  `&eventQueue` scores 440: one symbol is shared in one register, two are not.
- Imported C whose header defines the variables: `#define name D_ADDR` with an `extern` of that address-named symbol,
  or a `static` array when the function needs the address shared. 1 -> 0 on nine.
- Two of those loops had the wrong bound (37 for 25, 154 for 42). The end pointer in the target (`addiu $v1,
  %lo(D_end)`) gives the real count; the old judge placed the end address on its own and never compared it.

Failed experiments that would otherwise be repeated: `extern` for `sMapSavestates` in any type (`u32`, `s32`, `u32 *`)
left two stores out of order (310); the `static` array was exact.

What is controlled evidence and what is one function: every result is the judge's on the named function; the pad size
rule held on the six dispatchers.
