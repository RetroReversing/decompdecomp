---
title: A rotated character scan with its reads written twice is a plain while
kind: function
compiler: KMC GCC 2.7.2 -O2 -G0 -mips3 -mgp32 -mfp32
evidence: verified
date: 2026-12-26
---

**What it looked like:** a 90-instruction N64 function that recolours the text between `~` marks and then starts a message.
The inner loop reads each character twice, `lb $v0; lbu $a0`, once before the loop and again at its end, with the two
stop tests as `sltu; xori; sltu; and`. The saved best spelled both copies (`t = *p; c = (u8) *p; w = c - 0x41; if (..) {
do { ..; t2 = *p; c = (u8) *p; w = c - 0x41; } while (..); }`) with a temporary for each.

**What matched:** the function written plainly: `while (*p != 0 && *p != '~') { u8 c = *p; if (c >= 'A' && c <= 'Z') { *p = c
+ 0x4A; } else if (c >= 'a' && c <= 'z') { *p = c + 0x2A; } p++; }`. 783 -> 0 at the first compile (isolated judge, then
the app). `&` or `&&` between the stop tests, and an `s32` or `u8` toggle, all give the same bytes.

**Measured parts, from the saved best:** folding the reads into a `while` 365; the arms alone as if / else-if 768; both 310,
where `(u32) (c - 0x41) < 0x1A` keeps an extra `andi $v1, $a0, 0xff`, and `(u8) (c - 0x41)` or the two bounds is 0.
Dropping the draft's parameter copies or its outer `if` changes nothing.

**For the permuter:** decomp-repair rule `rotated_char_scan_peeled_reads_while` (#6551) does the fold, 783 -> 365; then the
existing `masked_range_bounds` (15) and `comma_reassigned_value_else_if` reach 0.
