---
title: agbcc's libgcc __udivdi3 is plain C from libgcc2.c, built without interworking
kind: finding
compiler: old_agbcc -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
A 984-byte routine right after libgcc's `__muldi3` in a GBA game whose project profile is `old_agbcc
-mthumb-interwork -O2`. It saves r4-r10, has a 0x20 frame, calls `__umodsi3` and `__udivsi3` in pairs, reads a byte
table (`__clz_tab`) after comparing with 0xFFFF / 0xFFFFFF, and returns with `pop {r4, r5, r6, r7, pc}`. The app listed
no function there: a gap after `__muldi3` is worth reading. `old_agbcc -O2` and `agbcc -O2`, both without
`-mthumb-interwork`, give the same bytes.

The source change, and the measured result before and after (scores, the judge used):
libgcc2.c's source as it is: `__udivmoddi4` as `static inline` with `UDIV_NEEDS_NORMALIZATION` 1, called by
`__udivdi3` with a null remainder pointer, and longlong.h's generic C macros (`__udiv_qrnnd_c`, `umul_ppmm`,
`sub_ddmmss`, `count_leading_zeros` with the `__clz_tab` lookup), on a little-endian `DIunion`. First compile:
984 bytes, none different outside the relocations, and all 20 relocations point where the game's do (17 calls,
3 table addresses). Compared with a script on the compiled object, not by the app's judge, which had no function to judge.

Failed experiments that would otherwise be repeated:
With `-mthumb-interwork` the object is 988 bytes: the return becomes `pop {r2}; bx r2` and pc-relative loads move.

What is controlled evidence and what is one function:
One function. The division routines it calls (`__udivsi3`, `__umodsi3`, `__divsi3`, `__modsi3`, `__div0`) are
libgcc's assembly (lib1thumb.asm), not C.
