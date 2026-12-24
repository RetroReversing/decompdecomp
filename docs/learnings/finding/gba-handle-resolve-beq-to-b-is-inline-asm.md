---
title: GBA handle resolve whose inner beq lands on the b past the null arm is an inline asm statement, not C
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

old_agbcc -mthumb-interwork -O2. `cmp r1, #0; beq NULL; ldr r0,=BASE; adds r2, r1; ldr r0, [r0]; cmp r2, #0;
beq L; ldrh r2, [r2]; adds r2, r2, r0; L: b JOIN; .pool; NULL: movs r2, #0; JOIN:`. The inner `beq` lands on a lone
`b` instead of on the join, and it repeats a null test the outer `if` already made. About 20 open functions of one
game have it and none of its 667 matched functions.

Why compiled C cannot have it (read from the agbcc source the app installs):

- `toplev.c` runs `jump_optimize(insns, JUMP_CROSS_JUMP, JUMP_NOOP_MOVES, ...)` after reload. After it only
  `thumb_reorg` (literal pools, plus a `b` over a pool when no barrier is within 1000 bytes), `shorten_branches` and
  `final` run, so the `b` here (the `else` skip) already exists at that pass.
- `jump.c` `follow_jumps` retargets a conditional jump when `next_active_insn (label)` is a simple jump followed by
  its BARRIER, and the loop repeats until nothing changes. `next_active_insn` (`emit-rtl.c`) skips notes, labels and,
  after reload, USE and CLOBBER.
- So something at L must be an active insn that emits no bytes. A same-register move is deleted by
  `delete_noop_moves` before the loop; the thumb port's `blockage` and pool `unspec_volatile`s are emitted only in the
  epilogue and in pools; `combine.c`'s leftovers are USEs. No simple jump had a note before its barrier in any dump
  of about 220 structural variants (each at -O1, -O2 and -O3). What remains is `asm` (`ASM_INPUT` / `asm_operands`).

What reproduces it (local compile only: the judge refuses inline assembly):

A plain `base = gRelocBase; p = obj->h;` under `if (obj->h) { ... } else p = 0;`, then

```c
asm("cmp %0, #0\n\tbeq 1f\n\tldrh %0, [%0]\n\tadd %0, %0, %2\n1:" : "=l"(p) : "0"(p), "l"(base));
```

gave a 65-line target's 57 instructions one for one (compared as text with the target's disassembly, not by the
judge), with no `do {} while (0)`, bank pointer or dead mask. jump.c cannot see the `beq` inside the statement, so it
lands on whatever follows: the compiler's `b`. It also explains the repeated `cmp` that CSE leaves (the second one is
in the asm), the `adds r2, r1` copy (the `"0"` constraint) and the functions that keep the result in r9 (`mov r9, r1`
after L: the asm works on a low register). An empty `asm("");` after the inner `if` in the best C (score 10) also
gives the branch.

So these functions need an inline assembly statement, which the judge refuses: don't spend attempts on the C.

Failed experiments that would otherwise be repeated:

Returning inline functions, ternaries, switch/goto/loop/do-while wrappers, statement expressions, `__builtin_expect`,
`L:;`, duplicated tails, agbcc and old_agbcc at -O1/-O2/-O3 with common flags. The earlier closest C (a macro with
`do { base = *bank; } while (0)` to keep the second test, score 10) differs only in the branch target.

What is controlled evidence and what is one function:

The pass order and the three rules are from the source. The asm form was compared on one function in full and on a
second of the same game (its resolve matched; two saved registers were still swapped). That the original was written
this way is an inference. A compiler that differs from this reconstruction of agbcc would also explain it.
