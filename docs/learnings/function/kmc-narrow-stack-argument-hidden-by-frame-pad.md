---
title: A pad that sizes the frame hides a missing s16 stack argument (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 146-instruction menu drawer with a loop that calls a
text-box helper of six arguments, two of them widths written `right - left`. The target extends the fifth before storing it,
`subu $v1, $v1, $a2; sll $v1, $v1, 16; sra $v1, $v1, 16; .. sw $v1, 0x10($sp)`; ours stored the `subu`'s result. The callee's
prototype had `s16` for the fourth parameter and `s32` for the fifth. The frame already had the target's size, because an earlier
attempt had put the one stack word into `struct { s32 handle; s32 pad[2]; }`.

The source change, and the measured result before and after (scores, the judge used): the fifth parameter declared `s16` (or the
argument cast to `(s16)`), and the record written as the plain `s32` it holds. `fast_judge.py`, then `setup.py try`:

| C | score |
|---|---|
| saved best | 200 |
| pad dropped alone | 217 |
| fifth parameter `s16` alone | 17 (the frame 8 bytes too large) |
| both | 0 |

The narrowed argument itself makes GCC's frame 8 bytes larger, so the pad was standing in for it. When a missing extension or spill
is left in a function whose frame is right only through an unread pad, drop the pad together with the fix. decomp-repair
`callee_s16_param_sra_narrow` (now for stack parameters too) then `unread_pad_record_scalar` reach 0 from the saved best.

Failed experiments that would otherwise be repeated: a pad of one word is as good as none (both 0 with the narrowed argument); a word
loop counter was worse (1115 from an earlier best).

What is controlled evidence and what is one function: the four scores above are one function's; that a narrowed stack argument costs
8 bytes of frame in general was not tested.
