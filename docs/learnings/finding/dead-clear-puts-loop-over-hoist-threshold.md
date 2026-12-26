---
title: A dead clear in a loop body keeps `0.0f` from being hoisted (5226 -> 0)
kind: finding
compiler: KMC GCC 2.7.2 (gcc-2.7.2-kmc), -O2 -G0 -mips3 -mgp32 -mfp32
evidence: verified
date: 2026-12-26
---

What the function looked like: a 572-instruction N64 navigation-mesh walk (KMC GCC 2.7.2 -O2). A `do { } while (done == 0
&& count < 20)` body tries three wall arms, each behind `vel.x * tri->ax + vel.z * tri->az < 0.0f`, then six recursive
edge calls, then steps to a neighbour triangle.

The target loads the zero at each test (`mtc1 $zero, $f0`, `nop`, `c.lt.s`). The typed draft kept it in a saved float
register: an extra `sdc1 $f24` / `ldc1 $f24` and a frame 8 bytes too large, with every stack offset off by 8.

What decides it: `move_movables` in `loop.c` hoists a constant when `threshold * savings * lifetime >= insn_count`, and
the threshold falls by 3 for each constant already moved. Here `-1` went first, so `0.0f` (savings 3, lifetime 3) was
hoisted up to 522 instructions and stayed in place from 523. The body had exactly 522 (`Loop from ..: 522 real insns` in
the `-dL` dump).

The source change: one dead assignment, `nextTri = NULL;` at the top of the loop body. The loop pass counts it; flow
analysis deletes it afterwards, so no instruction, reference count or live range changes. 946 -> 0 (app's judge).

Steps from the saved best (5226): typed records and the real callee signatures in place of `M2C_FIELD` and gotos (5681),
the `||` chain of six recursive calls written as six `else if` arms the compiler joins itself (1471), `touched = 0` moved
down to the first `vel` store (1186), `bounces = 0` before `count = 0` (60 points: where the clear of `count` is
scheduled), the dead assignment (0).

Failed experiments that would otherwise be repeated:

- Respelling the condition, the loop as `while` or `for`, result locals, a dot-product local or inline helper: the count
  stays 522, or (`for (;;)` with a `break`, 1060) the exit test changes too.
- Repeating the live copy `nextTri = tri;` in its branch: the count becomes 523, but the two extra references raise that
  local's priority over another's and swap two saved registers (135).
- Duplicating the `*out = tri; done = 1;` tail: registers right, one branch goes to the wrong copy (70).
- `u8`/`s16` for the `done` flag: over the threshold, but the flag's loads and stores change width.

What is verified and what is not: the count, the threshold and the exact bytes are; that the original had this very dead
statement is not. A dead `tri = 0;` before the copy in any one of eight
arms gave the same bytes. The rule
`loop_copy_after_dead_clear_unhoists_float_zero` proposes it.
