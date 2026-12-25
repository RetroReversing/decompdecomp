---
title: GCC 2.96 on the GBA, call argument order: a work-RAM function is an extern long_call that returns a value, and its globals are symbols
kind: finding
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

Functions of a GBA cartridge that call a routine in work RAM through a thunk (`ldr r4, =0x0300XXXX; bl _call_via_r4`), under
`camelot-gcc -O2 -mthumb -mthumb-interwork`. Every instruction was there, but the order of a call's argument loads and of
the literal loads differed. Three habits of the source decide it:

- The callee is `extern s32 D_0300XXXX() __attribute__((long_call));`, called by name. The call pattern then loads the
  address itself, after the arguments. A cast of the literal address (`((void (*)(s32))0x0300XXXX)(..)`) loads it before.
- It returns a value. With a `void` callee the last call of the function loads `r0` first; with `s32`, `r1`, `r2`, then `r0`,
  as in the target. Earlier calls look the same either way.
- A pointer global is a symbol (`extern Game *D_0300XXXX;`). Read as `*(Game **)0x0300XXXX`, its address load moves to the
  function's head, above the calls before its first use.

Two more, from a set-up routine:

- A halfword constant loaded as a word from the pool (`ldr r3, =0x1; strh r3, [r2]`) is a store through a dereference,
  `*(&g->f) = 1;` or `*(u16 *)((u8 *)g + K) = 1;`. A halfword member store, `g->f = 1;`, expands as a bit-field insert and
  gives `movs r3, #1`.
- `str` of a word then `strh`, kept in that order though the halfword's constant was ready first: both accesses volatile.

The source change, and the measured result before and after (scores, the judge used):

- 130 instructions, isolated judge: 1040 with a call to the thunk and the literal global, 510 with the long call, 0 with the
  symbol too. With a `void` callee and everything else right: 30. The app records it matched.
- 98 instructions, its sibling: 0 at the first compile with the same declarations. The app records it matched.
- 114 instructions, isolated judge: 3980 typed plainly, 220 with the dereferenced halfword stores, 0 with the volatile pair. The
  app records it and its copy at another address matched.

decomp-repair #5665 has the four rewrites as rules: `thumb_work_ram_thunk_call_long_call`,
`thumb_pointer_global_literal_as_symbol`, `thumb_halfword_member_constant_store_deref`,
`thumb_word_then_halfword_store_volatile`.

Failed experiments that would otherwise be repeated:

`-mcpu=arm7tdmi`, `-fno-schedule-insns` and `-fno-gcse` leave the 130-instruction function at 850 (cast literal callee, `void`);
`-fno-schedule-insns2` gives 1860. The argument types (`u8`, `s16`, `u16`, no prototype) don't move `r0`; only the return
type does. `-fno-strict-aliasing` makes the set-up routine reload its global at every store. All 24 orders of its four small stores are worse
than the volatile pair.

What is controlled evidence and what is one function:

The return type was varied alone on one function, with one callee. The bit-field insert was read in the compiler's `.rtl` dump.
Argument order that looks wrong under 2.96 is therefore no evidence of a later GCC until these are tried; GCC 3.0 itself was not
tested.
