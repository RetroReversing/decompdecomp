---
title: GBA handle resolve whose inner beq lands on the b past the null arm (disproved, plain C does it)
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

**Disproved.** A never-true call through a `const volatile` function type, as the last statement of the arm, gives this
branch in plain C: see `agbcc-dead-noreturn-call-keeps-beq-on-b.md`. The claims below that C cannot do it are wrong; the asm
form is still a fair guess at the original. The missed case is a note between the `b` and its barrier, left by a deleted
call.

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
  `delete_noop_moves` before the loop; the thumb port's `blockage` is emitted at the end of the prologue and in the
  epilogue (an active zero-byte insn, but never between a body branch and its target); pool `unspec_volatile`s come from
  `thumb_reorg`, after the jump pass; `combine.c`'s leftovers are USEs. No simple jump had a note before its barrier in any dump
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

(Disproved, see the top: these functions do match in C.)

Failed experiments that would otherwise be repeated:

Returning inline functions, ternaries, switch/goto/loop/do-while wrappers, statement expressions, `__builtin_expect`,
`L:;`, duplicated tails, agbcc and old_agbcc at -O1/-O2/-O3 with common flags. The earlier closest C (a macro with
`do { base = *bank; } while (0)` to keep the second test, score 10) differs only in the branch target.

Second attempt to disprove it (the claim held for this shape, under `agbcc` and `old_agbcc`):

- The wording matters. Compiled C does have a conditional branch that lands on a lone `b` in two other ways, neither of
  which makes this shape. A target more than 254 bytes away is printed as `b<!cond> .LCB; b target; .LCB:` (thumb.md
  `*cond_branch`), so the short branch lands on whatever follows, which can be a `b`: the game's matched `sub_0800F904`
  has `beq; b; L: b`. And `follow_jumps` gives up on a cycle, so a branch into an endless `b` loop stays on the `b`. Here
  the branch skips `ldrh; adds`, not a `b`, and the join is real code. Check for these before calling a function
  inline assembly.
- Nothing after the jump pass explains it. `thumb_reorg` puts its `b` over a pool before labels and jumps, and the `b`
  here also skips the null arm. `final` drops only same-register moves (already deleted) and compares already in the
  condition codes (thumb's `NOTICE_UPDATE_CC` never records any).
- About 56,000 random programs (nested if/loops/switch/goto/labels/inline helpers/`__builtin_expect`/computed goto,
  `-O1` to `-O3`, with and without `-g` and several `-fno-` flags) gave no such branch outside an endless loop, and in
  the 18,000 whose `-dJ` dumps were read no unconditional jump had anything but its barrier after it.
- A scan of the game's 876 matched functions found only `sub_0800F904` (the long form) with any branch onto a `b`.
- Not tried: `agbcp`, the C++ compiler (another front end and build, a Linux program that was not installed).

What is controlled evidence and what is one function:

The pass order and the three rules are from the source. The asm form was compared on one function in full and on a
second of the same game (its resolve matched; two saved registers were still swapped). That the original was written
this way is an inference. A compiler that differs from this reconstruction of agbcc would also explain it.

Third attempt: a "static inline helper makes it" claim does not hold:

- The claim: a `static inline` resolve (`h = *slot; do { base = *anchor; } while (0);`, a never-true
  `(u16)(u32)h & 0x10000` test, `if (h) h = *h + base; return h;`) gives the repeated test and the lone `b`. It gives
  the repeated test and a `b`, but the inner `beq` lands on the helper's return copy (`adds rN, rM`) one instruction
  before that `b`. A `beq` and a `b` in the right places are not the shape: read where the `beq` goes.
- Measured with the judge (old_agbcc -O2), saved best then helper: twelve open functions at 10 went to 230 or worse
  (240, 465, 980; one, already using a helper with a second inner test, went to 20 with the claim's exact body). About
  6,300 spellings of the helper (return type, fence, copies, argument form, caller form) on the smallest one gave no
  `beq` onto a `b`.
- "Only the handle copy before the re-test is missing" does not follow either: with that copy present and no return
  copy, `follow_jumps` sends the `beq` to the join (the score-10 row).
- What the same work did give, for a handle resolve stuck in the hundreds with the helper: write it in place in the
  `if` arm with the result variable itself (`other = (Actor *)a->partner; do { base = *bank; } while (0);` dead test,
  then `*(u16 *)other` + base into `other`). Two functions went 230 -> 10 and 460 -> 105; in the second,
  `fence_solver.py` then fixed the registers (20: two of these branch targets).

Fourth attempt, by reading the passes again (the claim held; no function was submitted):

- What could stop `follow_jumps` (`jump.c`) is an active insn at L that prints nothing, or a note between the `b` and its
  BARRIER. For the first: thumb.md's zero-byte insns are `blockage` (prologue and epilogue only), and `consttable_end`
  and `align_4` (from `thumb_reorg`, after the jump pass); `delete_noop_moves` runs before the loop and takes every
  same-register SET and PARALLEL; `ASM_INPUT` comes only from `expand_asm` (`stmt.c`).
- For the second, every place that emits a note late was read. `regmove.c`'s
  `emit_note_after (NOTE_INSN_DELETED, BLOCK_END)` looks like one, but it skips blocks that end in a jump and is under
  `#ifdef AUTO_INC_DEC`. `cse.c`, `combine.c`, `gcse.c`, `loop.c`, `stmt.c`, `flow.c` and `jump.c` all put the barrier
  directly after the jump.
- agbcc and old_agbcc differ only under `OLD_COMPILER` (`function.c`, `loop.c`, `thumb.c`, `toplev.c`, `unroll.c`), and
  none of those places touches this. `-O0` is the only level that skips the pass.
- Reserving registers, which settled the functions that save `r8` without `r7`
  (`agbcc-r8-without-r7-plain-c-forms.md`), changes the allocator and not this pass.

This is a reading of the source, not a proof: a difference between this reconstruction and the original compiler would
not show in it.
