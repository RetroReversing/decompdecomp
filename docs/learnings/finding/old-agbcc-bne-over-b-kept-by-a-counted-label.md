---
title: A short `bne` over a lone `b` is a label jump2 cannot delete (Thumb)
kind: finding
compiler: old_agbcc -mthumb-interwork -O2 (GBA)
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 204-instruction script-cursor updater, `old_agbcc -mthumb-interwork -O2`. The target has `bne L; b end; L:` where
our C gave one `beq end`. The compiler's own estimate for our branch was 254 bytes, the last distance a short
conditional branch covers, so it never took the long form. Nothing in the target's span could add 2 to the estimate.

The source change, and the measured result before and after (scores, the judge used):

60 -> 0 in the app's judge. The pair is not a long branch: it is `if (x == 0) goto end;` whose inversion jump2 refused,
because a label stood between the `bne` and the `b` (`no_labels_between_p` in jump.c).

    if (flag == 0) { lab: goto end; }
    ...
    if (count >= limit) {
        if ((u16)(u32)a & 0x20000) { a = 0; goto X; }        /* never true */
        call(b, 0, 0);
        if ((u16)(u32)o & 0x40000) { X: a = (Obj *)&&lab; call(a, 0, 0); }   /* never true */
    }

No instruction and no pool word comes from the two arms. Measured in the isolated judge, each beside the same rest:
- `lab: goto end;` alone, or `&&lab` in one never-true arm with nothing jumping into it: still `beq` (560).
- the arm entered by a `goto` from another never-true arm, as above: the pair is there (145, registers only).
- a function-local `static void *const t = &&lab;` used in one arm: the pair is there too (10), through
  `forced_labels`. It may leave a data object, so the form above was the one submitted.
- the last registers were `do { } while (0)` fences from `fence_solver.py` (145 -> 10 -> 0).
- the `goto` into the arm with no assignment before it made the two tests real code (4865 to 5260).
- (second session, same function, other registers left as they were) `&&lab` after an inner `if` of the same never-true
  arm: still `beq` (560). The load is there after combine and gone in the `.greg` dump: the flow pass after reload
  deletes the unreachable blocks before jump2 counts anything.
- `__label__ lab;` with a never-called nested `inline void *f(void) { return &&lab; }`: the pair is there, but the
  frame grows by 8 bytes (`sub sp, #8`, 3370). `declare_nonlocal_label` in stmt.c marks the label as preserved and
  allocates two stack words for it, so this form only fits a target that has them.

Why it works (compiler pass, the input it keys on), and what failed on the way:

jump2 runs `delete_barrier_successors` first, then counts label uses, then deletes dead code. An arm that follows a
barrier with no label of its own goes in the first step, before its `&&lab` is counted, so `lab` is deleted and the
branch inverted. An arm that begins with a label something jumps to is still there for the count. When it is deleted
later, `delete_insn` takes the use back only for jumps, not for an ordinary insn's reference, so `lab` keeps a count
of one and stays to the end.

Before looking for this, rule out a real long branch: compile with `-dp` and read the estimate. Each literal pool in
the span counts up to 4 bytes more than it takes. The match proves the bytes, not that the original was written so;
other C (or an inline `asm` branch, `gba-handle-resolve-beq-to-b-is-inline-asm.md`) can leave the same pair.
