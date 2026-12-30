---
title: A global's address in its own register for one store before a loop, while the loop reads the global directly
kind: finding
compiler: SN GCC 2.7.2 -G0 -mips3 -O2
evidence: verified
date: 2026-12-30
---

A 337-instruction N64 model drawer clears a global before its counted loop and reads it inside the loop. The target
builds the address at the top of the function and stores through it (`lui $a0, %hi(G); addiu $a0, $a0, %lo(G); ..;
sw $zero, 0($a0)`), yet the loop reads the global directly (`lui $v0, %hi(G); lw $v0, %lo(G)($v0)`). Ours, with one
pointer `p = &G; *p = 0;` used in both places, stored directly too: `lui $at, %hi(G); sw $zero, %lo(G)($at)`.

Why: a pointer used in the loop lives across the calls. When it gets no register, reload writes the constant address
into every access and deletes the set, so no `lui; addiu` is left. A pointer used only for the store is folded into it by
combine. The target's pointer escapes both: it has a second use, and that use leaves no code. The use is the loop's own
pointer being set from it after the loop's guard. CSE turns the second `&G` into a copy of the first pointer; that copy
is in the block after the guard's branch, so the first pointer is live across the branch, combine leaves it alone, and
global allocation gives it the first register the block's loads (`$v0`, `$v1`) leave free. The loop's pointer still gets
no register, and its set is deleted.

    first = &G;            /* was: p = &G; *p = 0; ... for (i = 0; i < n; i++) { ... *p ... } */
    *first = 0;
    i = 0;
    if (i < n) {
        p = &G;            /* p = first gives the same code */
        do { ... *p ... i++; } while (i < n);
    }

Measured with the project's judge: 510 -> 0.

What did not work, each alone at 510 unless a score is given: two pointers with the second set inside a plain `for`; an
inline helper taking the pointer; one pointer set again after the guard; the guarded do-while with one pointer. No pointer
in the loop at all: 966. The copy placed before the guard: 525 (the store does go through a register, but `$v0`, since the
pointer is then local to one block). `if (n > 0)` around a `for`: 356. The guard written `n > 0` over the do-while: 22 with `i = 0`
before it, 323 with `i = 0` inside it.

Verified on one function. The rule `loop_global_pointer_set_after_guard` (decomp-repair) makes the rewrite.
