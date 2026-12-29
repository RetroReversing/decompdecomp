---
title: A record duplicator whose "unexplained" frame hole and -O1 near-miss were a struct assignment and a for loop (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 102-instruction N64 function (the project's own profile, `-G0 -mips3 -mgp32 -mfp32 -O2`) that allocates a 0x48-byte record, copies
one of two source records into it, then allocates and fills a table of byte pairs. The target copies four words a pass (`lw $v0; lw $v1;
lw $a0; lw $a1; sw ..; addiu $a2, $a2, 0x10; bne $a2, $t0`) and then two more words. The saved best wrote that loop out by hand (2937).
Under `-O1` the same C scored 462 and then 312, so several sessions kept tuning it there. They were left with a frame of 0x28 against 0x30
and `$s0`/`$s1` exchanged. That profile was a false lead: a lower score of the wrong program.

The source change, and the measured result before and after (`fast_judge.py`, then the app's `compile_and_diff`):

Written once from the target with typed records, it was exact at its first judged compile: `*copy = *first;` for each copy, and
`for (i = 0; i < copy->table->count; i++)` reading `first->table->entries[i].a`. From the saved best, by library rules alone:

| edit | score |
| --- | --- |
| saved best | 2937 |
| both copy loops as one record assignment each (`staged_word_cursor_loop_record_assign`) | 242 |
| the guarded `do`/`while` with `off += 2` beside `i += 1` as a `for` over two-byte rows (`guarded_byte_offset_beside_counter_row_for`) | 60 |
| `lo = 0;` before the inner `if` set in each arm instead (`constant_init_into_both_arms`) | 0 |

What it shows:

- A copy loop of four `lw`, four `sw` and a step of 0x10 up to `source + K`, with one to three words after it, is GCC's block move: write `*d = *s;`.
- The 8 bytes of frame that nothing reads came with the `for`, not from a local: cc1 reports `vars= 0` for the guarded `do`/`while` and `vars= 8`
  for the `for`, whether the offset is stepped by hand or is the row index. No pad was needed, and the saved registers fell into place with it.
- The row index only decides the order in which the counter and the offset are set to zero before the loop.

What failed on the way, so nobody repeats it: under `-O1`, declaration orders, `s16` for the count, block-scoped cursors and `for` loops
over the hand-written copy (312 at best). With the record copies in place, byte pointers `(p + i * 2)[2]` in the `for` and the constant
in each arm, only the `addu` operand order stayed wrong; the row had to be a record or array element.
