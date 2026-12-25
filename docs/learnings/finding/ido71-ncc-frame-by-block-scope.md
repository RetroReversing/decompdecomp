---
title: NCC's frame order is function locals, its own call words, then each block's locals; m2c's flat declarations left 33 stack rows
kind: finding
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
families: [cpp_tested_virtual_calls_as_methods, m2c_done_flag_cached_goto_search_for_break, m2c_record_walk_byte_bound_goto_search_for_break, cpp_part_float_difference_setter_method, cpp_virtual_call_object_read_in_place]
---

## Case

A 470-instruction N64 stage update of a C++ game (three virtual calls through `{delta, index, fn}` entries on two object
kinds, two searches that end by setting a global flag, two frame matrices in the last block, one in the middle). The same
program ends at 4052 in C under ido-7.1 (and ido-5.3), at 1327 as C++ under ido-7.1-ncc, and at 0 with the scopes and
inline methods below, under ido-7.1-ncc and ido-5.3-ncc alike.

## Measured, from the typed C++ (project judge)

| change | score |
| --- | --- |
| typed C++, locals at function level, plain member stores | 1327 |
| locals in the blocks that use them, a counter of its own for the second loop, inline `setSpeed()` on the embedded part | 100 |
| the member the difference starts from read through an inline getter | 42 |
| the first virtual call made on the call's result, `f(x)->getMtx(&m)`, not on a named pointer | 27, stack rows only |
| declaration order below | 0 |

NCC gives a home to every declared local, register-only ones too, in this order, each below the one before:

1. the function-level locals, in declaration order;
2. its own words for call results held across a nested call (`f(g(a), h(b))`: `g`'s result);
3. the locals of nested blocks, in the order the blocks stand in the text.

So the offset of that call word says how many words are declared at function level, and a gap between two address-taken
locals of a block is its counters: here `mtx` (0x114), then `i, j, k`, then the count (0x104).

From m2c's draft the rules in `families` go 3393 -> 33 after the shipped m2c rules (with the draft written as C++ by hand);
the 33 are all stack rows, and only the block scopes, one result local and the shared float written out as literals were
left (33 -> 22 -> 11 -> 0).

## Dead ends

- Named float locals for the three matrix words passed to a call: 708.
- One counter shared by both searches: 1031.
- The searched id in a local, `id = ids[i]`: 280 or 1470, by place.
- A named object for the first virtual call: 48.
- Unused pad locals: NCC drops them, so they can't fix an offset.

## Evidence

One function, byte-exact by the project's judge under both NCC profiles. The layout order is read off this function's
frame and its variants; no controlled test was written.
