---
title: A vector cut to a length: the frame vector's copy is a record assignment, and a member store lets a global's load past
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 129-instruction N64 function that limits a vector to a
length, then `lw; lw; lw; sw; sw; sw` from a pointer into a frame array in one arm. The saved best was 80, `$s0` and `$s1` exchanged for
two parameters, with the copy's words staged in block locals and a one-shot loop round the body.

The source change, and the measured result before and after (scores, the judge used): `*(W3 *) end = *(W3 *) pos;` for the three words
and the one-shot loop opened, 80 -> 0 (app's judge). Alone the copy is 80 and the loop 145. From m2c's draft with its frame arrays the
copy alone is 551 -> 0. decomp-repair #6341 widens the rule `array_triple_struct_copy` to `M2C_FIELD` sources and staged words.

A second function of the same game, 145 instructions, stuck at 60 on one row, `sw $zero, 0xD0($s0)` before the load of a scalar pointer
global where the target has it after: the zero store is a record's member, `obj->xD0 = 0;`, not `*(s32 *) (obj + 0xD0) = 0;`
(60 -> 0). GCC 2.7.2 lets a scalar global's load pass a member store only. The library's `inferred_record_layout` finds it.

Failed experiments that would otherwise be repeated: `register` or a copy for the exchanged parameters (80).

What is controlled evidence and what is one function: every subset of the edits was judged on each function.
