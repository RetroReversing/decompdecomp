---
title: A falling object's update is NCC C++, typed from the target; an absolute-value macro closed around a comparison, and one pointer local per block
kind: function
compiler: mipspro-7.2.1-ido5.3-ncc -O2 -mips2 -G 0 -non_shared -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 648-instruction N64 class method, `void update(self, now, dt)`: four virtual calls through the object's own vtable at 0xD8, six matrices in the
frame, velocity integration, effects, landing. Ten claims released it without a score because m2c's draft does not compile: it takes the integer
register arguments of the virtual calls and of the variadic-looking helpers for floats. The function's address is in eight class tables
in the ROM, beside its neighbours: the methods of one class share their file's C++ profile, so the profile of a matched neighbour in the table
(`ncc-missile-update-conditional-setter-keeps-member-address.md`) is the one to try first.

The source change, and the measured result before and after (scores, the judge used):

Written from the target with one class and scoped matrices: 646 of 648 instructions at the first compile, **0** (isolated judge) after three
more. From the exact source, one change undone at a time:

- `-Wab,-r4300_mul`: without it 900. The signs are a `nop` between a `mul.s` and a following `mul.s` or branch that no other flag adds.
- `ABS(self->height < 10.0f)` with `#define ABS(v) ((v) > 0.0f ? (v) : -(v))`: a comparison inside the macro. The target makes 0 or 1 in `$v1`,
  then `mtc1; cvt.s.w; c.lt.s` against zero and `negu $v0, $v1` for the other arm, and branches on `$v0`. Writing the plain comparison gives 1785.
- Frame words: every block has its own `void *` for a spawned object, the landing block three (one for each kind it spawns), declared above its matrix;
  one shared pointer scores 378. A truth value tested in a chain (`hit != 0 && hit != 2 && (locked = f()) && hit != 5`) has a word too: 395
  without it. A block's matrix sits below its scalars, so the gap above each matrix counts the words declared before it.
- `rate = speed; if (rate == 0.0f) rate = 0.01f;` as a local, and `x, y, z` copied out before `identity(&mtx)` and back in after.

Failed experiments that would otherwise be repeated:

- An unused `s32` in the block adds no word under this front end (395): the local has to be used.
- The back end does not show here: `mipspro-7.2.1-ido5.3-ncc`, `mipspro-7.2.1-ncc`, `ido-5.3-ncc` and `ido-7.1-ncc` are all exact with the flag.
  The missile method beside it needs the first, so that one is kept for both.

What is controlled evidence and what is one function:

One function, judged exact. The flag, the macro and the shared pointer were each undone alone. Which local owns the last word is not settled by the bytes: a
used `f32 delay` in the last block is exact as well.
