---
title: Every early-out branch slot holding the return's `sll $v0, $s1, 16`: an s16 count returned directly, not through m2c's result local
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 135-instruction function that calls a lookup at four corners and appends each new halfword result to an array of four,
returning how many it stored. In the last block the target fills the slot of each early exit with the return's own first
half (`beq $a0, $v1, L; sll $v0, $s1, 16`), and L is `sra $v0, $v0, 16`.

m2c turned those slots into a result local copied on every path, `s16 v; s32 n; v = n; if (..) { v = n; .. } else { v = n; }
return v;`. Kept as statements the copies take a register, `move $v1, $s1; sll $v0, $v1, 16`: saved best 315.

Exact two ways (app's judge, 0):

- the smallest edit of the saved best: drop every copy, `return (s16) n;` (315 -> 0). `return n;` without the cast is 900;
- the plain source, exact at the first compile: `s16 n = 0; s16 v; .. v = lookup(..); if (v != a[0] && v != a[1]) { a[n++] = v; }
  .. return n;`. With `s32 v` 460, `u16 v` 1440, `u16 n` 1050.

From the saved best the plain form is three edits, each worse alone (the counter `s16` 1090, `a[n++] = v` for the shifted
address 1555, the copies dropped 900), 0 together. The library's 2271 children of the saved best (2235 scored) held no
improvement.

decomp-repair rule `narrow_result_copies_of_counter_returned` (#6476) makes the first edit in one child.
