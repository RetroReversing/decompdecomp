---
title: GCC 3.0 code judged under GCC 2.96: second writes that vanish decide who gets a register
kind: finding
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

**Do not submit the filler described here.** Several of these rewrites are assignments that are never read, steps that undo each
other or empty `do { } while (0);` blocks: they explain what GCC 2.96 does, they are not the original's C, and neither a
submission nor a repair rule may add them. (The rule made from the first one was removed from decomp-repair.) When only filler
closes the gap, stop there and record that the plain C is exact under GCC 3.0. What is ordinary C, and may be used: one local for
two addresses, the order of statements, a named constant, a halfword member read into a word local, the function's own flags.

Six Thumb functions of a game built by GCC 3.0 (gba-gcc-296-near-misses-are-gcc-30.md), each exact as plain typed C under a
scratch GCC 3.0 and then short under 2.96 by registers, by the order of two constants or by one hoisted shift. Scores are the
isolated judge's; the app recorded 0 for each function.

**A frame address set twice** (98 instructions, with `-fno-strength-reduce`; a two-word array on the stack that a loop fills and
passes on, `mov r6, sp; mov sl, r6`). `b = buf; b++; b--;` (gba-gcc296-frame-address-priority-of-gcc30.md) does nothing here:
the array is read by element, so its address stays in an addressof register until after cse1 and cse2 folds the steps without a
REG_EQUAL note. `b = buf; b++; b = buf;` leaves the note, 2.96 halves the priority: 65 -> 0.

**A base pointer that would take the stack register** (82 instructions; `ldr r3, [r6]`, then the sums `h + 0x80`, `h + 0x1CC`,
`h + 0x1D0` and three stores of zero). Sums with a multiple of 4 that are still immediates at `.lreg` make the base's class
`STACK_REG`, and block-local allocation leaves such a register to global.c. The zero and the address temporaries, local to the
block, then take `r3` and `r2` first, and the base gets `r1`. What puts all three in global.c, where the base goes first: one
local for both stepped addresses (`z = &h->a; *z = n; z = &h->b; *z = n;`), and as the zero a local that already died once (the
first call's result, `n = f(0x41); g(G, n); ... n = 0;`, which also wishes for `r1`). 75 -> 25; then the last address formed
after the last store (`*z = n; w = &h->c;`), so that reload finds `r2` free: 25 -> 0. Before that, the order of the statements
that form the addresses was worth 455 -> 75.

**A constant compared twice** (70 instructions; two halfword checksums, `if (s == 0xFFFF) s = 0;`). The first test written on
the shifted value, `(u32)(s << 16) == 0xFFFF0000`, and the second constant named in a local before the loop (`k = 0xFFFF; ...
if (t == k)`): its set keeps its note and update_equiv_regs moves it to just before its one use. 230 -> 20; the two output
pointers copied into stepped locals (`q = arg3; q++; q--;`) gave the last 20.

**A shift hoisted above its guard** (82 instructions; a list relinked by a count-down loop under `if (n - 1 > 0)`).
`find_if_case_2` (ifcvt.c) of 2.96 counts the wrong arm's instructions, so a guarded block of one instruction is converted and
the shift that partial redundancy elimination left on the edge moves above the guard. A second copy inside the guard that
vanishes later (`if (n - 1 > 0) { last = prev; i = n - 1; do ... while (--i != 0); }`, the loop using `last`) makes it two.
65 -> 0.

**The order of a flag's two constants** (the 98-instruction function; `movs r3, #2; movs r0, #0; str r3, [r7]; b`). The arm
sets a result local of its own first, then stores, and ends in a fence and a jump: `t = 0; *out = 2; do { } while (0); goto
out;`. The fence stops the first scheduler from moving the copy up. 60 -> 0.

**Halfword members and counters** (66 instructions). A `u16` member read into an `s32` or `u32` local gives the plain
`ldrh`, and a counter incremented before the swap's stores gives the target's order: 1110 -> 245 -> 0.

How to find which applies: compare the two compilers' `-da` dumps, `.lreg` first (class, references, live length), then `.greg`
("Using reg N for reload"). A register that `.lreg` does not list under "Register N in M" was left to global.c.

A saved draft that is exact but for `movs r0, #5; subs; bge` where the target counts up (`movs r0, #0; adds; cmp r0, #5; ble`)
needs no C change: judge it with `-fno-strength-reduce` first (110 instructions, 700 -> 0).
