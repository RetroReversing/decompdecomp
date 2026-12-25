---
title: IDO NCC - an argument register order and a vtable in $a2 come from a derived object passed as its base class
kind: finding
compiler: ido-7.1-ncc / ido-5.3-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 675-instruction N64 HUD radar drawer of a C++ game: three counted loops over tables of object pointers, eleven
virtual calls (`lh $t6, 0x60($a2); lw $t9, 0x64($a2); jalr $t9; addu $a0, $t6, $a3`), and calls that take two objects
(`f32 getApproxActorDistance(Vehicle *, Object *)`). The signs that it was not C: `bc1f L; nop` where the C front end
gives `bc1fl`, the mode byte loaded again (`lui; lbu`) at each test, and C stalling at 1311.

NCC converts a pointer to a derived class into a pointer to its base with a null test (`p ? (Base *) p : 0`) even when
the base stands at offset 0. The optimiser removes the test, and no instruction of it is left, but the temporary has
taken part in register allocation and in the order the arguments are set up. So with the callee's parameter declared
as the BASE class and the argument an object of the derived class, the object goes to `$a3` and its table to `$a2`
(they are `$a2` and `$v1` without it), and `addiu $a1` comes before `addiu $a0`.

The source change, and the measured result before and after (the skill's `fast_judge.py`, ido-7.1-ncc):

| Source | Score |
| --- | --- |
| C with typed records, ido-7.1 and ido-5.3 | 1492 |
| the best C form | 1311 |
| the same C file through NCC, unchanged | 397 |
| a class with virtual methods, the object compared as `hud->self != &world->veh` | 315 |
| the third parameter of one callee is the base class | 40 |
| the second parameter of the distance function is the base class too | 0 |

Exact under ido-5.3-ncc as well.

Failed experiments that would otherwise be repeated:

- Which parameters are the base class matters: both parameters of the distance function 148, the first alone 100, every
  callee's object parameter 2288, the HUD's own object member declared as the base 1773.
- The mode test as an inline function or a ternary 432, the above/below flag as a ternary 865, an inline getter or a
  named local for the other object 48 (the frame grows by 8 or 16 bytes).
- A member that is an address must be read as a pointer: with the world pointer read as a word and added to, the
  otherwise exact file is 2095.

What is controlled evidence and what is one function:

One function, verified. The conversion's effect was isolated on it by changing one prototype at a time. Its m2c draft
reaches the same bytes with decomp-repair rules (`cpp_word_argument_object_as_base_class`,
`cpp_third_argument_object_as_base_class` and the rules merged with them).
