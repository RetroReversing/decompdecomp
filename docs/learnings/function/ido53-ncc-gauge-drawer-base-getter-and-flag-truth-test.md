---
title: An N64 HUD gauge drawer is C++ over IDO 5.3 (`ido-5.3-ncc`), where a base-class getter, bare flag tests and a word-returning callee decide the registers
kind: function
compiler: ido-5.3-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 583-instruction N64 function that draws a turning gauge: two angles to whole degrees, three neighbours of a ring of
twelve halfwords, three matrices each behind the same three-case switch, then a loop of three calls. The project's
default is C, `ido-7.1`.

Signs in the target, before writing anything:

- `lwl $at; lwr $at` block copies, and a shifted value put in a fresh register then moved back
  (`sll $t1, $v1, 5; move $v1, $t1; sw $t1, 0x10($sp)`): IDO 5.3's back end;
- a virtual call through a `{s16 delta; s16 index; fn}` table whose float result is kept;
- that call's object in `$a2` and its table in `$a1` (`lw $a2, 4($t0); lw $a1, 0x1A0($a2)`), not the first free
  registers: the object is next passed to a callee that takes its base class.

The source change, and the measured result before and after (scores, the judge used):

By hand with `fast_judge.py` under `ido-5.3-ncc`, each row added to the one above:

| source | score |
|---|---|
| first typed C++ | 1098 |
| `scroll = (f32) angle * 1.0666..` with the cast written | 452 |
| `struct Vehicle : Object`, the callee taking `Object *`, and the kind read through an inline getter of the base (`hud->obj->getKind()`) | 114 |
| the word flag declared between the byte flag and the loop counter | 94 |
| a callee whose result nobody reads declared to return a word: the next value goes to `$v1` | 64 |
| degrees, the three ring indices, the scroll offset and the two texture rows held in named locals, in the frame's order | 0 |

The first C++ scores 2909 under `ido-7.1-ncc`, 9020 as C under `ido-5.3` and 9842 as C under `ido-7.1`. The exact source
scores 1845 under `ido-7.1-ncc`.

On the exact code in m2c's spelling, one more thing the front end cares about: `(flag != 0) ? A : 0.0f` for
`flag ? A : 0.0f` at six places goes from 0 to 1300. NCC keeps the compared operand in a frame word from one arm to the
next, where the bare flag is loaded again (`lbu $t7, 0xA7($sp)`).

Failed experiments that would otherwise be repeated:

- The base class alone, with the kind still read off the derived pointer: 452 to 984. It pays only together with the getter.
- `if`/`else` for the byte flag 2975, `if` ladders for the angle 2461 (both conditional expressions in the source).
- Inline helpers for the absolute value and the degrees: no change.
- Writing the absolute value's arms out by hand: 1520 against 1098.

What is controlled evidence and what is one function:

The rows are one function, each edit judged alone on the row above. decomp-repair's rules (RetroReversing/decomp-repair#5935)
take m2c's untouched draft to 0 under the same profile. The draft compiles only as C++ and only once its unaligned table
copies are records; the matrices must be written before the switches, and three steps do not pay one at a time (853 to 100
together).
