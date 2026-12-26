---
title: A menu drawer whose table key is scaled again at every compare, its byte indexes read through inline getters (KMC GCC 2.7.2 -O2)
kind: function
compiler: KMC GCC 2.7.2 -O2 -G0 -mips3 -mgp32 -mfp32
evidence: verified
date: 2026-12-26
---

**What the function looked like.** 891 instructions: a ladder of pad buttons that picks two icons, a second ladder that
picks a text from the selected mission's key, and a loop that draws rows. The saved best (31508) was m2c's draft with one
wrong width: the key was read as a word where the target has `lhu`.

**The symptom.** The key of the selected record is compared three times in a row, in three places. The target loads the
two index bytes once and keeps them in `$a0` and `$a1`, but forms the record's address again, all eleven instructions of
it, before every compare. With `T[D_A].subs[D_B].key` GCC's cse shares the products too, and only one address is left.

**The source.** Written once from the target with the records and prototypes of its matched neighbours: 9725. Then

- the two bytes through `static inline u8` getters: `itemText(getMenu(), getItem())`, or `T[getMenu()].subs[getItem()].key`
  without the helper. Both are 0. Each inlined call truncates its result into a byte register of its own, so cse
  finds the load again but not the products made from the register; combine drops the extensions afterwards.
- the row's value drawn at the end of both arms of the `if` before it, not once after it. Once is 165: `i++` is then
  scheduled above the call. The target shows it by an if/else in the first arm whose `else` jumps into the second arm.

**What does not separate the products.** Index parameters of type `s32`, `u8`, `s16` or `u16`, byte or word locals set
before each compare, the reads in a comma, getters that return `s16` or `s32`: 5850 to 8180. Two helpers with parameters of
different widths used in turn split two compares out of three (3520), which is what an older match in the same file
(`func_80052400`) does; three distinct widths are not to be had. Products made in an `s16` local (`o = menu; o *= 20;`)
split all three with byte parameters, and stop at 100 with the last sum's operands the wrong way round. A predicate that
returns 1 or 0 keeps the products apart too but leaves its flag behind (5414 at best).

**From m2c's shapes.** Put back into the finished source one at a time: colours staged in locals and a guarded do-while
are still 0; a shared draw call behind gotos 40, and the library's `goto_run_copy` takes it to 0; the button ladder as
one `||` with the constants in commas 1305, and decomp-repair's new `m2c_comma_constant_ladder_whole_arms` takes it to 0.
Its `u8_global_index_inline_getters` makes the getters (9190 -> 0) and
`duplicate_tail_call_into_nested_if_else_arms` the two copies of the last call (165 -> 0).

**Evidence.** The isolated judge, and the app for the final source. One function.
