---
title: agbcc and old_agbcc emit reg+reg ldrb/strb through reload_combine when the constant is the base
kind: finding
compiler: old_agbcc, agbcc -O2
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

Thumb has `ldrb rD,[rB,rI]`, but agbcc's address check accepts REG+REG only once reload is done, so it is not
chosen while the code is being generated. It can still appear: after register allocation `reload_combine`
(reload1.c) folds `rX = K; rX = rX + rY; [rX]` into `rX = K; [rX, rY]`, where `K` is a constant, `rX` the register
that held it and `rY` any register.

So "no plain C gives a register+register unsigned load or store" is wrong. This gives both, with `-O2`, under
old_agbcc and agbcc (controlled snippet, compiled with the pinned toolchains, no game code):

```c
struct S { u8 pad[0x298]; u8 d; };
void e2(struct S *p) { p->d = 0; ((struct S *)0x02000000)->d += 1; }
```

The second access comes out as `ldrb r1,[r0,r2]` / `strb r1,[r0,r2]` (agbcc swaps r0 and r1): `r0` is
`0x02000000`, `r2` is the `0x298` still in a register from the first access. The `-da` dumps show the addition
present before reload and deleted afterwards, with the memory address now `(plus r0 r2)`.

The source change, and the measured result before and after (scores, the judge used):

No match came from it. These shapes, under the same compilers, keep the separate `adds` (compiled, not judged):

- a variable index on a constant or symbol base, `((u8 *)0x02000000)[n]`, `SYM[n]`, `b = (u8 *)K; b += n; *b`: the
  sum is written to the index's register, or to a third one, not to the constant's;
- a base loaded from memory, `PTR[n]`, or passed as an argument, `p[n]`: there is no constant;
- a descending fill loop over a constant base: `adds r0, r1, r3` is a three-register add.

Failed experiments that would otherwise be repeated:

On a GBA game, three small functions have `ldrb r0,[r5,r3]`, `ldrh r3,[r3,r2]` and `strb r2,[r1,r3]` where the base
register was loaded from memory. reload_combine cannot make those: it needs the constant. Their saved C compiled with
agbcc, without -mthumb-interwork, still has the separate `adds`; so does agbcp. They sit beside code with a private
register convention (values passed in r5, r7 and r8), so hand-written assembly is the likely explanation, not proven.

What is controlled evidence and what is one function:

The reg+reg output of the snippet and the shapes that keep the `adds` are controlled compiles. The conclusion about
the three game functions is an observation.
