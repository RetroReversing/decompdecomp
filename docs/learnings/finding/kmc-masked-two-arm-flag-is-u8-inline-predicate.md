---
title: A flag made in two arms, masked with andi 0xFF and tested again is an inline predicate with two returns that returns u8
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 44-instruction function tests one bit of a state word in front of a float compare. The target makes the bit's 0 or 1 in two arms,
masks it and tests it again: `and; beqz $v0, L; j M; li $v0, 1; L: move $v0, $zero; M: andi $v0, $v0, 0xff; beqz $v0, ..`. The saved
best, `if (((G & K) != 0) & 0xFF)`, had only `and; beqz` (610: six rows missing).

The source is an inline predicate:

```c
static inline u8 is_set(void) {
    if (G & K) {
        return 1;
    }
    return 0;
}
```

used as `if (is_set()) { if (compare) { return 1; } } return 0;`: 610 -> 0 (app's judge). `is_set(G & K)` with an `s32` parameter
is also 0.

Both parts of the predicate matter, measured on this function:
- `return (G & K) != 0;` and `return (G & K) ? 1 : 0;` 1010;
- the two returns with an `s32` return, masked in the caller, 1010.

The caller's shape matters too: `if (!is_set()) { return 0; }` in front 200, `return is_set() && compare;` 517; the nested `if` and
`if (is_set() && compare) { return 1; } return 0;` are both 0.

The compiler's dumps were not read: why the narrow return keeps the arms is not established here. It is one function.

decomp-repair rule `masked_flag_u8_inline_predicate` (#6504) makes the edit from the saved best (610 -> 0) and from m2c's draft
(1881 -> 886, then `guard_tail_return_hoist` -> 0). `flag_test_through_byte_inline_predicate` is the sibling for a zeroed flag tested
with no mask, and [a raised flag kept by a byte return](kmc-raised-flag-kept-by-byte-return.md) the one for a chain of compares.
