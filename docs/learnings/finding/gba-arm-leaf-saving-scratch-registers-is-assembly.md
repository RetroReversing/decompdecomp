---
title: an ARM leaf on the GBA that pushes and pops r0-r3, or reads a pool past the next function, is hand-written assembly
kind: finding
compiler: agbcc_arm -mthumb-interwork -O2
evidence: controlled
date: 2026-12-29
fix: check three signs (scratch registers saved and restored, `ands rX, rX, rX` as a zero test, one literal pool for several functions), then set the object's functions aside together.
---

What the function (or case) looked like and the exact compiler and flags:
Eleven ARM functions of a GBA sound driver (two interrupt switches, two sample packers, four mixers, three echo passes),
with the dead tail of one mixer split off as a twelfth, 20 to 480 bytes. They hold no privileged instruction, so the
app's rules had set only the two packers aside. The signs:
- `push {r1-r12, lr}` ... `pop {r1-r12, lr}; bx lr` in a function that calls nothing, and `push {r0, r1}` ...
  `pop {r0, r1}; bx lr` in a three-line one. GCC saves only r4-r11 and lr. (A varargs prologue pushes r0-r3 too, but
  drops them with `add sp`, it never pops them.)
- `ands r8, r8, r8` before a conditional: GCC writes `cmp r8, #0`.
- `ldr r0, [pc, #0xa7c]`: the word lies after the last of the functions, one pool for the whole object.
- a five-instruction piece nothing branches to, ending in a `b` into the middle of the function before it: a dead tail
  its author left behind. GCC deletes unreachable code.

The source change, and the measured result before and after (scores, the judge used):
C with the same meaning, judged locally under agbcc_arm: the two interrupt switches 515 to 925, the echo passes 4,675 to
5,640, the mixers 13,665 to 16,965. One function of each kind was also tried with -fomit-frame-pointer and at -O1: none
pushes r1-r3. No match in C: the functions are set aside with the evidence above.

Failed experiments that would otherwise be repeated:
More spellings of the mixers. The 2,640 bytes from the first packer to the last echo pass are the same in a second
game, so the C that calls them is worth comparing between the two games, not these.
