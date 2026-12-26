---
title: A found-flag table search is a `for (;;)` with `continue`, and the flag is zeroed before the result (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two 37-instruction N64 name lookups in one file, the same but for two offsets and the record size: walk `n` records, call a
string compare, set `found = 1; r = p;` on a hit, step the pointer and the counter, stop when found. The target tests
`sltu; beqz` once at the top and closes the loop with `beqz $s2` back to the count's reload, `addiu $s1, $s1, 1` in the slot.
Only register rows were left: `found` in `$s2`, the result in `$s3`, the first parameter in `$s4`.

The source change, and the measured result before and after (the app's judge):

- m2c's `loop_1: if (i < n) { ..; if (found == 0) { goto loop_1; } }` written `for (;;) { if (i < n) { ..; if (found == 0) {
  continue; } } break; }`: 65 -> 65 alone, but `found` moves to its register.
- `found = 0; r = 0;` instead of `r = 0; found = 0;`: 65 -> 75 alone.
- Both: 0. decomp-repair `found_flag_goto_search_forever_for` (#6264) makes them as one child.

Why: with loop notes the uses in the loop count more, and global.c then has the result and the parameter tied (4 refs
over 16 live insns, priority 0.500 each), the parameter first by number. Zeroing the result one statement later makes its
life one instruction shorter, so it goes first. `passes.py` shows the tie in its allocation table: when two values
print the same priority and are swapped, move one's first set by a line.

Failed experiments that would otherwise be repeated:

- `while (i < n) { ..; if (found) break; }`, `for (; i < n; )` and `do { if (i >= n) break; .. } while (!found)`: 1006, the loop is
  rotated and the count's test copied to the bottom, with an 8-byte larger frame.
- `while (i < n && !found)`: 1706.
- `do { r = p; } while (0);` round the result's set with the goto loop (an earlier search's best): 20, `found` and the
  result swapped. `do { if (i >= n) return r; .. } while (!found);` with the zeros the first way round: 20 too.

What is controlled evidence and what is one function: both functions reach 0 with the same source, each half was judged
alone on the first, and the rule makes the match from the saved best (20), the plain form (65) and m2c's draft (75).
