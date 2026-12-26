---
title: The last word of a 12-byte record copy left in `$a2` is not an argument of the next call (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 73-instruction N64 actor set-up (`func_8003F548`) under `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`. Before a call the target has
`lw $v0, 0xC; lw $v1, 0x10; lw $a2, 0x14; sw; sw; sw; jal`, and `move $a0, $s2` stands before the statement in front of the copy.

The source change, and the measured result before and after (scores, the judge used):

m2c reads `$a2` as a third argument. The callee's matched C takes two. `d->pos = s->pos;` on a three-word record and the
call with two arguments: 65 -> 0, and in the app. The saved best had the words in temporaries and the call in a fence.

Failed experiments that would otherwise be repeated:

- None: the first compile was exact. `signatures.py` offers both readings ("takes 2, but the target sets `$a2`: keep the argument
  unless it only held a temporary"): three loads off one base with the third in the argument register is that temporary.

What is controlled evidence and what is one function:

One function, both edits made at once. Rule `word_triple_copy_stale_last_argument` makes the same child from the saved best and from
m2c's own spelling (405 -> 0); `word_triple_record_copy` covers the copy whose leftovers are all of the call's arguments.
