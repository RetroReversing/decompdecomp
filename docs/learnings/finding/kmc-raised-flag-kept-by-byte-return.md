---
title: A flag copied into $v0 in the slot of the branch over its raise, and tested there, is an inline predicate that counts in a word and returns u8
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two functions (69 and 56 instructions) test a halfword id against eight constants and then branch on the answer. The target
has the flag in a register of its own and tests a copy of it: `beqz $v1, L; move $v0, $a1; li $a1, 1; move $v0, $a1;
L: beqz $v0, ..`. The saved bests (`flag = 0; if (id == A || id == B ..) { flag = 1; } if (flag)`, or `flag = A || B ..;`) had
`beqz $v1; nop; li $a1, 1; beqz $a1`: both stuck at 305.

The source is an inline predicate whose local and return differ in width:

```c
static inline u8 is_special(u16 id) {
    s32 r = 0;
    if (id == A || id == B || ..) {
        r = 1;
    }
    return r;
}
```

or, without the helper, a byte copy before the test: `u8 b; b = flag; if (b)`. Both 0 (app's judge), 305 -> 0 on each function.

By width, on the 69-instruction function with the inline helper: `u8` return with an `s32` or `u16` local 0; an `s32` or `u32`
return with an `s32` local 305 (the same instructions as no helper at all); a `u8` local under any return, and a `u16` local
under a word return, 400. The parameter's width, or reading the global inside the helper, changes nothing. A cast in the test,
`if ((u8) flag)`, is 400: the narrowing has to be a copy.

Hypothesis (dumps not read): the byte copy is another machine mode, so cse does not merge it into the word flag.

In the function where the test sits in a loop, a clean `for` with the inline predicate was 910 (loop.c hoists the two table
addresses); the goto loop of the saved best with the byte copy is exact.

decomp-repair rule `raised_flag_tested_through_byte_copy` (#6476) makes the edit in both spellings; controlled by running it on
each saved best (one child, 0). `flag_test_through_byte_inline_predicate` is the sibling for one compare with a constant.
