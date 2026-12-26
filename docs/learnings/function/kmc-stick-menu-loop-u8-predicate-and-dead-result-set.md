---
title: A stick-driven menu loop from the target, a u8 predicate tested in place and a result set in the leaving arm that nothing reads
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function looked like: a 310-instruction N64 menu loop (a table of `{callback, halfword}` records counted by a
loop, the analog stick read each pass with a repeat timer, a confirm state, a second wait loop at the end), its saved
best at 6449: m2c's untouched draft. The menu loop it is called from had matched the same day.

The source change (isolated judge, then the app: matched, 0). Written once from the target with that caller's records,
prototypes and helper it was 305 at the first compile, and 0 with one statement moved:

- `jal; move $s6, $zero` then `beqz; move $s5, $zero`: one direction is zeroed before the call, the other after it. Both
  before it was the 305.
- `addiu $s2, $v0, 0x18; bnez; addiu $s2, $v0, 0x14` is `time = f() + (D != 0 ? 6 : 5) * 4;`; m2c's two assignments are
  the same code.
- `sltu; xori 1; negu; and` on the held direction is `if (time < f()) { dirs = 0; }`, and `slt; negu; and` on the index
  is `if (++sel >= count) { sel = 0; }`.
- `j L; move $s3, $zero` as the loop's way out, with `move $v0, $zero` at the function's end: a result local set in the
  leaving arm, `ret = 0; break;` and `return ret;`. The constant is propagated to the end and the set stays though
  nothing reads it. `return 0;` alone is 375.
- "May the buttons be read yet" as a `static inline u8` with a `return` for each arm, tested in the `if` itself. A word
  local that holds its result loses the `andi $v0, $v0, 0xff`.
- The flag that the first arm may clear is tested twice (`if (held) { if (f(1)) { held = 0; .. } } if (!held) { .. }`),
  where m2c has a copy of the flag and a `goto` into the `else`.

Each m2c form put back alone into the finished source: the word stepped and tested with `& 0x8000` 400, the masked
wrap 442, the scalar table 505, the copied flag 635, an `s8` direction 795, the open-coded predicate 960, the main
`goto` loop 2010, the last `goto` loop 2110.

From the saved best the library reaches 0 alone with decomp-repair #7128's rules: `goto_backward_loop` 5239,
`m2c_goto_loop_shared_tail_exit_break` 4242, `m2c_masked_wrap_step_compound` 2887,
`m2c_guarded_clear_u8_inline_predicate` 2157, `byte_argument_local_halfword_test_s16` 1435,
`m2c_record_table_scalar_count_loop` 795, `m2c_retested_byte_flag_goto_into_else` 300,
`constant_return_set_before_loop_break` 0. Before them its greedy chain stopped at 1650 after 4,500 variants.
