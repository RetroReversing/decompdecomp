---
title: A search loop left by goto keeps the limit reloaded where break does not (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

A 150-instruction N64 part drawer with an inner search over a counted entry array, KMC GCC 2.7.2
`-G0 -mips3 -mgp32 -mfp32 -O2 -g`. The target hoists what the compare reads (with a copy the code after the loop
reads through) but reloads the limit every pass and has no entry test.

`do { if (e->id == s->cur->id) { goto found; } j++; e++; } while (j < m->count); found:;` scored 0 on the app's
judge. The same source with m2c's `loop: if (!=) { ...; goto loop; }` scored 540 (nothing hoisted).

Failed: `break` in place of the `goto` (do/while, `for (;;)` or `while`) scored 1095-1445 (rotated loop, the limit
hoisted); a plain counted `for` 473 (an entry test); an inline search helper 1305.

Measured on one function. decomp-repair rule `goto_search_loop_do_while_found` makes the rewrite.
