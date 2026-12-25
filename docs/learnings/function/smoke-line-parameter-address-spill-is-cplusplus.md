---
title: A smoke-line update whose spilled parameter address says C++ (IDO 7.1), m2c's draft to 0
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 270-instruction N64 update of a line of 24 smoke puffs: a short loop round a random-number call, a long loop over
parallel float arrays with a matrix copy and move, a spawn call, and the address of the object's matrix passed to several
calls. Recorded under `ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`. The target makes the matrix
address in `$a0` and keeps it in the frame (`addiu $a0, $a0, 0x80`, `sw $a0, 0x6c($sp)`, then `lw $a1, 0x6c($sp)` at each
call). C kept it in one more saved register (`addiu $s6, $a0, 0x80`, `move $a1, $s6`).

The source change, and the measured result before and after (scores, the judge used):

The app's judge; the draft was typed with two rodata floats as literals (6178). Steps that mattered, in chain order:
- fields m2c cached in locals read in place: 4148;
- the call's three float arguments (one sum, two fields) read into locals first, for `lwc1 $f12` and `mfc1`: 3304;
- the counter and cursor m2c copies to save slots round a call written as a plain `for`: 2638;
- the long do/while as a `for` that forms its cursor from the counter: 2232 -> 1887;
- an empty `if (alive) {}` before `return alive;`: 502. This one is a stand-in, see below;
- the spawn result stored in the field and tested there, no temporary: 302 -> 235. The store then sits in the delay slot
  of the `beqz`;
- `width = 20.0f; width += t * 200.0f;` for `width = 20.0f + t * 200.0f;`, since the C front end puts the product first:
  235 -> 220;
- the tested difference set in the test, `if ((gap = p->x - v) <= ...)`: 142;
- frame rows only: the matrix as `f32 m[16]`, `arg0 + 0x80` written at each use, two float locals merged, locals reordered: 0.

Compiled as C++ (ido-7.1-ncc, same flags) clean source is exact with no empty test, no split sums and no padding.

Failed experiments that would otherwise be repeated:

- Without the empty test the submitted C is 1403 under ido-7.1. About thirty other spellings of the conditions, loops and
  the returned flag did not move the address out of `$s6`. `if (1) alive = 1;` does, for the same reason as the empty test.
- Rewriting m2c's stepped cursor as `(v + 1) * 4` with the old offset strength-reduces differently from `v * 4` with
  the offset moved by 4.
- Setting the difference on the line before the test turns the sum's operands round in C. In C++ that form is exact.

What is controlled evidence and what is one function:

One function; every score is of the whole function. That the C++ front end gives an inner `if`'s end and the end of the arm
round it a label each, so that uopt counts one block more and the saved register no longer pays, is inferred from uopt's
first-use charge and from these scores. It was not traced in the compiler. The practical rule: when ours holds a
parameter's address sum in an extra saved register and the target spills it, judge the function under ido-7.1-ncc before
adding an empty test. The repairs are JSON rules in decomp-repair #5762.
