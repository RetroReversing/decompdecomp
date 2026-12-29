---
title: ring heap, free-list insert, file read, frame timer and text width: eight typed rewrites
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the functions looked like: eight functions of one N64 racing game's engine (69 to 141 instructions), saved bests 485 to
2265, mostly m2c drafts, several of them wrong programs (a list insert that wrote the link before reading it, a tail never
set, group fields read from each other's offsets). Each was written once from the target with typed records.

What made each exact (exact judge, then recorded by the app):

- Drain loops over `groups[g].recs[i].head`: every access as a full subscript, never a held group pointer, and
  `while ((n = groups[g].recs[i].head) != NULL) { f(n); }`. Testing the member and passing it again: 1900; with `n`: 0.
- Insert into a list sorted by address: `while (p->next != NULL && p->next < n) { p = p->next; } prev = p;`. The
  `do { t = p->next; prev = p; if (!t) break; p = t; } while (p < n);` of the draft: 315. Rule `trailing_pointer_insert_walk_as_while`.
- A heap block's neighbours: the group's base, records and size read into locals first, the record and end computed, and only
  then the walking copies (`bottom = base; lo = bottom; top = bottom;`): 240 -> 0. `x = a - b; if (x < size) { x = 0; }`
  gives the target's `slt; xori 1; negu; and`.
- A frame timer: `(now - old) * 64 / 3000` as an operator. The division helper written as a call: 430. Rule
  `u64_helper_literal_call_as_quotient`. Its `ldc1` pool words are the literals `1.0` and `1.0 / 300.0`.
- Text width with an inlined glyph lookup that retries with the changed case: `u8 up = c; ...; up = change(up); if (up == c)`.
  With `up = change(c)`: 505, as the target copies the argument twice (`move $a0, $a2; move $s0, $a2`). Rule
  `call_result_local_starts_as_argument`. The width is added in each arm, not through a local (55 -> 0).
- A buffered file read (DMA in blocks): exact at the first compile from `for (done = 0; done < total; done += chunk)`.

Failed experiments that would otherwise be repeated: a two-level inline finder for the glyph lookup (the inner result is
tested again, `beqz $v0`); `while (n--)` for a count compared with -1 in a register (it is `n = count - 1; while (n != -1)`).
