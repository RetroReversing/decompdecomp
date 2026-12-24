---
title: sn281 fp32 double segment vectors
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp32
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 123-instruction N64 function that tests a
segment built from a position and a direction (both three doubles) with double compares, frame 0x60 holding four
three-double records. sn-n64-281 -G0 -mips3 -O2 -mfp32, set for this function only.

The source change, and the measured result before and after (scores, the judge used): vector records copied member by
member, and each end point built whole before the next one is started (copy from the position, then compound add of the
scaled direction, for the first; then the same for the second). With both copies ahead of both add groups the app's
judge scores 921 (register and order rows only); with each destination finished first, 0. Pool doubles are literals.

Failed experiments that would otherwise be repeated: whole-struct assignment of the copies (9466, word copies);
interleaving the two destinations per component (2151); writing the y offset as `+= -0.25` (1611). The same source
scores 5702 under gcc-2.7.2-kmc -mgp32 -mfp32 -O2 and 3220 under SN with the -mgas -meb -mcpu=VR4300 -mhard-float
extras, so try the plain flag set before tuning.

What is controlled evidence and what is one function: the scores are one function's, measured with the app's judge.
The library's `local_store_group_swap` already makes the group move from the 921 form.
