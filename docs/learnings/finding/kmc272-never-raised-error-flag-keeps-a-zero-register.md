---
title: A saved register set to 0 and never read is an error flag nothing raises (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Symptom: a 79-instruction function whose loop over 0xF8-byte records clears `$s5` (`addu $s5, $zero, $zero`) and never
reads it, keeps 1 in `$s6`, masks the loop test with it (`sltu $v0, $s3, $s4; and $v0, $s6, $v0; bnez $v0`) and ends
`addiu $v0, $zero, 1`. Drafts write `while (1 & (i < n))` and `return 1;`.

Source: `s32 err = 0; for (i = 0; !err & (i < n); e++, i++) { .. } return !err;`. `!err` is folded to 1 in the loop
test and in the return. Without the use in `return !err` the flag's register and its save are gone (1162, against 690
with it). That the folding happens after the flag was given its register is an inference from the output, not
read in a dump.

The other steps, KMC judge scores: the parameter moved in place to its header, `arg0 = (s32 *)((u8 *)arg0 + (*arg0 * 12 +
0x14));`, instead of a local (125 -> 0); the pointer stepped before the counter in the `for` header (295 -> 125); `*arg0++`
for the header read instead of `*arg0` and `arg0 + 1` 290.

From the saved best (923), decomp-repair's `parameter_offset_header_in_place`, `never_raised_flag_masked_for`,
`char_cursor_pair_one_record_step_first`, then `volatile_global_plain` and `scaffold_strip`: 874, 875, 292, 22, 0.

A sibling test in the same game, `sltiu $v1, $s6, 1; andi $v0, $v1, 1; beqz` before a loop masked with that value, is
`for (i = 0; !busy & (i < 8); i++)` with a flag that is raised; there `&&` gives the same bytes.
