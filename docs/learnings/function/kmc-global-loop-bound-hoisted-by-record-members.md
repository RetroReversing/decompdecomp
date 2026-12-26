---
title: A loop's global bound stays in a register when its stores are record members
kind: function
compiler: KMC GCC 2.7.2 -O2 -G0 -mips3 -mgp32 -mfp32
evidence: verified
date: 2026-12-26
---

**What it looked like:** a 28-instruction N64 setter that walks voice-channel records and stores two words in each whose
handle matches, returning the count. The target loads the global channel count once, tests it (`blez`) and copies it
for the loop (`move $t1, $v0`; `slt $v0, $a3, $t1`). The saved best was m2c's `goto` loop over a cursor started at a
member (`p = BASE + 0x18`, offsets 0x28, -0xC and 0), inside `if (COUNT > 0)`.

**What matched:** the matched neighbours' shape, a `for (i = 0; i < COUNT; i++, p++)` over a record pointer, `count++`
first in the arm, and `t = speed; if (t == 0) t = 1;` before it. 780 -> 0 at the first compile (isolated judge, then the
app). The 8-byte frame needs no pad: adding one costs 2.

**Measured parts, from the saved best:** the `for` with rebased offsets but plain `*(s32 *)((s8 *)p + K)` stores 625, with
`lui; lw` of the count again each pass; the cursor left at the member 2115; the same `for` with each access written as
`((struct { u8 pad[K]; s32 f; } *)p)->f` 0; that with the counter's earlier `= 0` left beside the `for`'s own 850.

**Controlled:** plain casts against record members, all else equal, is 625 against 0. That GCC lets a plain word store
alias the global count, and not a record member's, fits the reload but was not read in a dump. decomp-repair rule
`m2c_member_cursor_guarded_for_member_records` (#6528) takes the saved best to 0 in one child.
