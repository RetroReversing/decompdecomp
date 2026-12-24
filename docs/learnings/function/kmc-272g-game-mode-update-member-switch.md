---
title: A game-mode update routine from a typed rewrite (KMC GCC 2.7.2 -O2 -g)
kind: function
compiler: KMC GCC 2.7.2 -O2 -g
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 441-instruction N64 per-frame game-mode
update. It bumps a counter global, switches on the word at a global mode pointer, then switches on a HUD event (jump
table) with timed `u32 -> f32` ratios clamped to 0..1. KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2 -g`.

The source change, and the measured result before and after (scores, the judge used): m2c's draft judged 9777 and the
library's families stopped at 7295. A typed rewrite reached 0 (app judge): the elapsed time unsigned (no `(f64)` plus
2^32 bias), `if`/`else if` clamps, a call written in each arm where m2c had `goto block_N`, and the three-value test as
`(t == 1 || t == 2 || t == 3) == 0` with the rare arm last. The last step, 660 to 0: after `D_counter++;`,
`switch (*ptr)` on a `u32 *` global loads the word before the prologue saves; reading it as a record member
(`switch (ptr->mode)`) lets the load sink below the store, as the target has it. Callees whose results are used as
words had to be left as implicit `int` (their narrow prototypes add `andi`/`sll; sra` at the caller).

Failed experiments that would otherwise be repeated: `mode = *ptr;` before the increment, a local copy of the pointer,
`+= 1` and `x = x + 1` for the increment (all 670 to 710).

What is controlled evidence and what is one function: one function. The record-member step is what
`rule:global_pointer_deref_member_read` already writes (checked on the pre-step source: it emits the exact child).
