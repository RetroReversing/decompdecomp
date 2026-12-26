---
title: Loads ahead of a search loop's guard with only the shift and sum behind it mean base[index], not a pointer walk (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 49-instruction N64 lookup: a hash picks a bucket (first index and count, two `lhu`), and a loop compares the names of that
bucket's 8-byte records until one is found or the count runs out. The target reads the first index and the table's base, then has
`beqz $s1; move $s3, $zero; sll $v0, $v0, 3; addu $s0, $v0, $v1` and steps `$s0` by 8.

m2c writes a pointer walk with everything inside the guard, `if (n != 0) { ret = NULL; p = (first * 8) + *tab; do { .. p += 8; n--; .. }
while ((found == 0) & (n != 0)); }`, which stops at 120: the guard is then taken before the two loads. The source kept index and base:

    found = 0; n = t->b[h].count; i = t->b[h].start; e = t->ents; ret = 0;
    while (!found && n != 0) {
        if (stringCompare(e[i].name, name) == 0) { found = 1; ret = arc + e[i].off; } else { i++; n--; }
    }

loop.c makes the cursor from `e[i]`, so the shift and the sum are its preheader code, after the guard; the loads and clears are the
program's own statements, before it. The order of the statements ahead of the loop does not matter (three orders gave 0).

Measured with the app's judge: the typed loop 0. A stepped pointer in the same typed source 495, or 125 with its set-up inside the guard.
`t->ents[i]`, the base read again in the loop, 1138. A pointer to the bucket (`b = &t->b[h]`) adds an `addiu 8`: 935. On m2c's draft the
index alone stays at 120 and the set-up moved ahead with the flag still cleared before the call is 440; with the flag cleared after the
call as well, 0. decomp-repair rule `found_flag_search_cursor_index_base` (#6326) does all of it in one child.

Same session and profile, two shorter ones:

- A predicate over two calls that m2c writes `if ((f(..) == 0) || (x = 0, .., v = 1, (g(..) == 0))) { v = 0; } return v;` is
  `if (f(..)) { x = 0; .. if (g(..)) { return 1; } } return 0;` (200 -> 0). `if (!f(..)) return 0;` first is 660, and an `else { return 0; }`
  on the inner test 400. Rule `m2c_comma_flag_or_test_two_call_returns` (#6326).
- An integer 3D distance that stores its three `subu` results to `$sp` had a local `{ s32 x, y, z; }` record, the integer twin of the
  float one: three `s32` locals with their address taken stop at 184 with a frame 8 bytes too small, the record is 0. Rule
  `integer_difference_triple_stack_record` (#6326).

One function each.
