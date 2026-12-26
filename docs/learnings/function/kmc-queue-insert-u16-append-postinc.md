---
title: A queue insert's append is `buf[i++] = v` with a `u16` counter, not a masked word and a named copy (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 61-instruction N64 queue insert, gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2`: copy a halfword list to a stack
buffer up to a position, append the new entry, step the count, copy the rest, `memcpy` back. Three register rows were
left. The target copies the counter, masks the copy and steps the counter itself after the store:
`move $v0, $a2; andi $v0, $v0, 0xFFFF; ...; sh $a1, ($v0); ...; addiu $a2, $a2, 1`. Ours had the copy in `$v1` and
stepped that (`addiu $a2, $v1, 1`).

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, the 0 confirmed in the app's judge.

- Saved best, `u32 i; ... j = i; buf[j & 0xFFFF] = v; i++;`: 15.
- `buf[i++ & 0xFFFF] = v;` with `u32 i`: 105. `u16 i` with the named copy kept: 105.
- Both, `u16 i; ... buf[i++] = v;`: 0. The rest of the masked source may stay as it was.
- Written plainly from the start (a record parameter, two `for` loops over `u16 i`, `buf[i++] = arg1;`): 0 at the first
  compile.

Library: decomp-repair rule `masked_append_index_u16_postinc` (#6370) makes both edits as one child, 15 -> 0.

Failed experiments that would otherwise be repeated:

- In the plain source, `buf[i] = v; i++;` as two statements, before or after the count's step: 105. The count stepped before
  the append: 385.
- `j = i++; buf[j & 0xFFFF] = v;` with a word `i`: 15, the same rows as the saved best.
- `prove_chain --families all`: none of the 400 children judged improved on 15.

What is controlled evidence and what is one function:

Controlled on this function: undoing either half gives 105, and the rule recovers the match from the old best. That the
post-increment's own temporary, not the named `j` the second loop also uses, is what takes `$v0` is read from the
registers and not traced through the allocator.
