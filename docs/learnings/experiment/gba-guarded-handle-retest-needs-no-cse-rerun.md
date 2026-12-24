---
title: A guarded handle resolve that tests the handle twice (solved since)
kind: experiment
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

**Solved since**, in plain C with the stock flags: `agbcc-dead-noreturn-call-keeps-beq-on-b.md`.
The conclusions below that no C gives the branch are wrong.

Target shape, seen in about 30 open functions of one GBA game and in none of its matched ones: an outer
`if (self->handle)` around a resolve that tests the handle again, `ldr r3, [r0]; cmp r3, #0; beq; ldr r0, =BASE;
adds r4, r3, #0; ldr r0, [r0]; cmp r4, #0; beq; ldrh r4, [r4]; adds r4, r4, r0; b`, else `movs r4, #0`. The inner
`beq` lands on the then-arm's own `b` over the else arm.

On a 50-instruction case (the app's judge, `old_agbcc -mthumb-interwork`): read the handle once into `u16 *h`; under
`if (h)`, `anchor = &base_word; p = (u32) h; do { base = *anchor; } while (0); if (p) { p = *(u16 *) p;
if (p & 0x10000) base = 0; p += base; }`, else `p = 0`.

- `-O2`: 955 (the inner test is folded away).
- `-O2 -fno-rerun-cse-after-loop`: 15 (the inner `ldrh` register and the branch target).
- `-O2 -fno-rerun-cse-after-loop -fno-gcse`: 10. Only the branch target is left.

A 130-instruction case with the same shape reaches the same single row (10) from a `static inline` resolve helper, at
`-O2` with or without either flag. So the flags keep the inner test for one spelling; they are not what the branch needs.

The branch: no spelling moved it (inner test as `while`/`for`/`switch`/`goto`/`do` forms, else arms, ternaries, outer
loops with `break`, `__builtin_expect`, returning inline helpers), nor did agbcc, `-O1`, `-O3`,
`-fno-thread-jumps`, `-fno-cse-follow-jumps`, `-fno-cse-skip-blocks` or `-g`. `follow_jumps` in this compiler's
`jump.c` (nearest public source) declines after reload only when something sits between the label, the `b` and its
barrier. One lead: with a `static inline` helper that takes `&self->handle` and returns the resolved value, the inner `beq`
lands on the copy of the result just before the `b` (230 on the 50-instruction case). Retyping the helper's local and
return value did not reach the target (225 at best; where the `beq` lands in those was not checked).

How far the flag is established: of the game's 678 matched functions, 1 uses `-fno-rerun-cse-after-loop`; with it
added, 628 of the other 677 stay exact and 49 do not. A per-function setting at most, never the project's default.

## Second pass (2026-12-24): why `old_agbcc` does not write this branch

Read from the installed source (the nearest public release, so the binary could differ):

- The pass after reload (`jump_optimize`, the `.jump2` dump) sends a conditional branch whose label is followed by a
  plain jump to that jump's own target (`follow_jumps`). After reload, loop notes no longer stop it.
- It declines only if an insn that counts as active sits between the label and the `b` (`USE` and `CLOBBER` do not
  count after reload), or if something other than the `BARRIER` follows the `b` in the RTL.
- No way to either was found. Register self-moves were already gone by the `.greg` dump (0 self-moves among 7,500
  register moves in the dumps of 1,500 generated programs). The empty `blockage` insn comes from the Thumb prologue
  and epilogue code. The places in `cse.c`, `combine.c`, `gcse.c` and `stmt.c`'s loop rotation that add a jump put its
  barrier next to it.
- `thumb_reorg` runs later but only adds a jump to make room for a literal pool, and that one would land right after
  the pool, not past the null arm.

Generated sources, `old_agbcc -mthumb-interwork -O2`, some with the two flags above: nested if/loop/switch/inline
wrappers round a handle resolve, random control flow, dead tests placed through the resolve, and the same with
`__builtin_expect`. About 33,000 compiles gave no conditional branch landing on a lone `b`, and about 25,000 `.jump2`
dumps gave no note between a jump and its barrier. This is a search result, not a proof.

In the ROM's disassembly, the other conditional branches onto a `b` in this game are the long form of far branches
(`beq L; b far; L: b other`), a different thing; only the handle form has `ldrh; adds` before the label.

So more spellings of the resolve are unlikely to help. Not tested: whether the original compiler differs from
`old_agbcc` in this pass, and whether the original source had a statement that compiles to an empty insn there (inline
assembly is not allowed in a match).

## Third pass (2026-12-24): an empty insn gives the shape; other ARM compilers do not

Compiled locally on a reduced case (the 50-instruction form above, cut to the resolve and one call). The installed macOS
`agbcc`, `old_agbcc` and `agbcc_arm` are built from the same pinned commit as `agbcc-source`, so on this install the
source read above is the binary's.

**Probe (diagnostic only; inline assembly is never part of a match).** `asm("");` after the inner `if` and still inside
the outer then-arm, with `old_agbcc -mthumb-interwork -O2 -fno-rerun-cse-after-loop -fno-gcse`, gives the target's
shape: the inner `beq` lands on a label that holds only the then-arm's `b`. The same statement in the outer else arm,
or inside the inner `if`, changes nothing. So the position is exact: the insn has to sit between the inner `if`'s end
label and the jump to the outer join.

**Plain C does not make such an insn here.** An insn has to stay in the RTL through `.jump2` and print nothing. In
`thumb.md`, `final.c` and `jump.c`:

- an `asm` with an empty string is one;
- `blockage` is another, and only the prologue and epilogue expanders emit it;
- register self-moves are deleted by `delete_noop_moves` at the start of the pass, before jumps are followed;
- there is no redundant-compare case: `NOTICE_UPDATE_CC` in `thumb.h` never records a condition-code value;
- `USE` and `CLOBBER` do not count after reload.

Tried at the probe's position, none gave the shape: self and identity assignments (`p = p`, `p += 0`, `p |= 0`), casts
there and back, `(void)p`, empty `do`/`while`/`if`/`switch`, a copy through a block local, `long long`, struct or union,
labels, empty inline helpers, `__builtin_alloca(0)` and `__builtin_expect(p, 0)`.

**Other compilers, no `asm`.** The reduced case and a `static inline` resolve form left no conditional branch on a lone
`b` with any of: `agbcc`, `old_agbcc` and `agbcc_arm` (`-O1`, `-O2`, `-O3`, and `-O2` with the two flags), `agbcp`
(`-O1`, `-O2`, `-O2` with the two flags; run through the app's compiler path), or `arm-none-eabi-gcc` 14.3 (Thumb and
ARM, the same four levels; installed as agbcc's assembler and preprocessor, not a GBA profile). `mwccarm` was not
installed.

What is left: a compiler build that differs from these in the second jump pass, or an original source that had inline
assembly or a macro expanding to it. Neither is established. (The functions match without knowing: see the top.)
