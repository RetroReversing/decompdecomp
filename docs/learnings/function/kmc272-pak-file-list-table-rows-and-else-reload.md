---
title: A pak file list: m2c's cursors are table rows, and the last result is reloaded in both else arms
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 186-instruction N64 function that reads 16 controller-pak file states and prints a line for each. The saved best (840) was wrong: it stepped the
name row for empty slots too, and one failure path returned the wrong value. Dropping its dead counters shows its real distance, 2972.

Written from the target with the SDK's file-state record and two-dimensional name tables: 650 at the first compile; the name row counted
by valid files and the extension bytes as `u8` 110; then 0 (the app's judge) with `else { r = G; }` on both device tests and one `return r;`.
With the reload once after the ifs, combine folds the load into `$v0` (seen in the .combine dump); the target loads `$fp` and copies it.

Cursors and offsets stepped beside the counter must all become rows together: some of them 2042 to 2902, all 110. A row's first word read
by a cast is `*(s32 *) &T[i << 5]` (10); `T + i * 0x20`, a row's element or a record's member gave 660 in that otherwise unchanged source, though the member is
exact in the typed one.

Controlled: decomp-repair `m2c_stepped_table_cursors_as_rows` then `shared_reload_result_in_else_arms` (#6616) make 3277 -> 110 -> 0 from
m2c's draft with its names and stack arrays mended by hand.
