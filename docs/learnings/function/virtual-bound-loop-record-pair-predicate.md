---
title: virtual bound loop record pair predicate
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
A 79-instruction N64 function: for every entry from a member of the object up to that member plus a virtual call's
result, search a table of 0x1C4-byte records for one whose two bytes at +8 equal the entry's, then call a layout
function with a pointer chosen by whether one was found. SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp64`.

The source change, and the measured result before and after (scores, the judge used):
The app's judge. Exact (0) on the second compile of a typed rewrite (searched best 1650, m2c draft 4851), made from
two matched look-alikes in the same game: the outer loop
`for (i = self->first; i < lastIndex(self, self->first); i++)` with `lastIndex` a `static inline` around the virtual
call, and the compare as `static inline s32 sameId(Rec *r, Id *y) { Id *x = &r->id; return x->a == y->a && x->b ==
y->b; }` in a `while (1)` with `break` over `&((Rec *) table)[j]`.

Failed experiments that would otherwise be repeated:
- Predicate passed `&record->id` instead of the record: 925. Predicate reading `r->id.a` with no local pointer: 625.
- No predicate, the compare written in the loop: 1165.
- The virtual-call bound written in the `for` condition, not in an inline helper: 556.
- m2c draft with only its inner goto loop rewritten: 3691; plus the outer loop: 2858. No single step gets close.

What is controlled evidence and what is one function: the scores are controlled isolated compiles; the shape is shown
on one function.
