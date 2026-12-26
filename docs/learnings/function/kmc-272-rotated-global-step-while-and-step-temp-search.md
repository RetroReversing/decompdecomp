---
title: Global-step loops as while and a step-temporary search as for, from m2c's draft
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 223-instruction N64 current-item selector, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2` (the function's own profile, no
change). It searches a table of 16-byte records for a pointer, steps one of two halfword globals round a ring until a
`u16` table read at it names the found index, then acts on the record. Its saved best was m2c's untouched draft (6718).

Two loops look rotated in the target and are plain source loops:

- the search: `addiu $v0, $v1, 1` sits in the slot of the `beq` that leaves, then `addu $v1, $v0, $zero`. m2c names it
  `t = i + 1; if (T[i].p == a) { G = i; break; } i = t;` in a guarded loop. It is
  `for (i = 0; i < N; i++) { if (T[i].p == a) { G = i; break; } }` with an `s16 i`.
- the ring: `lhu $v1, G; bne ..; addiu $v0, $v1, 1` at the bottom and the same before the loop, `sh $v0, G` at the head. m2c names it
  `v = (u16) G + 1; if (T[G] != K) { do { G = v; if (v >= N) { G = 0; } v = (u16) G + 1; } while (T[G] != K); }`. It is
  `while (T[G] != K) { G++; if (G >= N) { G = 0; } }`: the step is the body's first statement.

Written once from the target with one record array (`{ Obj *obj; u16 kind; u8 pad[10]; }`) it was 0 at the first compile
(`fast_judge`, confirmed by the app's `compile_and_diff`: matched).

The steps from the draft, judged one at a time and together:

| edit | alone | together |
| --- | --- | --- |
| the `u16` tables read as `u16`, not as m2c's words | 5658 | 5658 |
| both ring loops as `while` | 4508 | 3408 |
| the search as `for` | 5493 | 1733 |
| the record array for the `D + i * 0x10` reads (`typed_record_loops`) | 5699 | 0 |

By the library: `typed_record_loops` 5909, `step_temp_search_do_while_for` 3209, `global_step_rotated_guard_while` 505,
`typed_record_loops` 0 (decomp-repair #7020 has the two loop rules). `prove_chain --families all` with them also gets
to 0 from the draft, by another order.

What did not work: without the two rules, `prove_chain --families all` stops at 4774 from the draft (400 variants) and at 2299 from the
typed draft (1,500 variants), through one-shot loops and dead `goto`s round the search, not the source's loops. The chained store
`B = A = G;` for two stores is the same code. With m2c's scalar `extern` for the record table, its address is
hoisted into `$a2` and `$s0` (1733); the array subscript keeps `lui $at; addu $at, $at, $v0; lw %lo(T)($at)`.

Verified on this one function; that reorg makes the copied step in the slots is read from the target's shape, not
traced in the compiler's dumps.
