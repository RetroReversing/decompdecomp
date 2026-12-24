---
title: A pointer relocator's loop counter and header pointer exchange $a2 and $a3 (one-shot loop, 255 -> 0)
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 70-instruction leaf in an N64 game rebases the pointers in a loaded chunk header (`field = field - oldBase + base`),
then two words of each 32-byte record. The target keeps the header pointer in `$a3` and the loop counter in `$a2`;
a plain counted `for` has them exchanged, because global.c ranks the header (42 references) above the counter (10).

Three steps, each a rule in decomp-repair, scored with the exact judge:

1. The field the draft read early into a temporary (the target's load order) is a plain update between its
   neighbours: 255 -> 235 (`early_field_read_temp_in_run`).
2. The `for` that is the whole body of `if (count != 0)` written inside `do { } while (0)`: the counter's references
   count one loop level deeper and it takes `$a2`: 235 -> 25 (`guarded_for_loop_one_shot`). One wrapper is enough; more
   change nothing. This is scaffolding, or a statement-like macro in the original.
3. `rec = base + (n << 5); W(rec, 0x10) = W(rec, 0x10) - ...;` written as `W(base + n * 32, 0x10)` on both sides:
   25 -> 0 (`element_pointer_local_field_update_inline`). Either half alone (inline with `<< 5`, or `n * 32` with the
   pointer local) stays 25: the two address sums have their operands in the other order.

Failed: a third parameter reused as the counter, `do { } while` for the `for`, a typed header structure with a
`static inline` helper (1015), and wrapping each statement in its own one-shot loop (525 and worse).
