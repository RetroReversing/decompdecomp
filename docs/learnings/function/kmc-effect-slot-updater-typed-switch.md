---
title: A 1428-instruction effect-slot updater rewritten as typed records and one switch
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-27
---

What it looked like: an N64 routine that walks an array of 44-byte effect slots, switches on a kind byte through a jump table and draws lines of sprites from one point to another (`sqrt.s`, a normalised step, a float loop calling a sprite routine). The machine draft stood at 92336.

The source was written again from the target rather than repaired from the draft. Fast judge scores, then the app's verdict (byte-identical):

1. Typed records for the slot, the owner and its box, one `switch`, inline packets: 10091.
2. The global picked by a flag stored in each arm of an `if`/`else`, a pointer local for the owner's box in each arm: 9943.
3. `sqrtf` declared, so GCC emits `sqrt.s` with the library call as its fallback; each drawing case given its own block with `s32 n = 0;` and its floats; the angle's step held in a local; the byte clamp's computed arm cast, `x * 3 < 0x100 ? (s16) (x * 3) : 0xFF`: 1643, the frame exact.
4. The elapsed-time test joined to the range test with `&&`, the angle stepped in the `for` header: 1115.
5. The slot pointer stepped at the end of the loop's body: 65 (kmc-loop-pointer-step-place-decides-inverted-jump).
6. The angle cleared after its loop: 0 (kmc-dead-reset-after-loop-picks-shared-zero-register).

The clamp's cast matters because fold-const.c turns `x < 256 ? x : 255` into a minimum, which leaves one register and one store; with a conversion in one arm the conditional stays and each arm stores its own argument (`j; sw $v0, 0x10($sp)` against `li $t1, 0xff; sw $t1, 0x10($sp)`).

Each step taken out of the finished source, alone, and what a library step gives back: the clamp's cast 2285 -> 0, the counter's initialiser 2910 -> 0, the box pointer 2010 -> 0, the global stored per arm 1560 -> 0, the angle's step local 1400 -> 0, the pointer's step 1578 -> 0, the reset 65 -> 0.

What is controlled evidence: those seven steps. The first typed rewrite is not something the rules make from the machine draft.
