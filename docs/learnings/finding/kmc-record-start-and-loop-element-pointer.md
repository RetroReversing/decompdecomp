---
title: "Where a record starts, and one pointer per loop pass: KMC GCC register and address rows decided by the declaration"
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

Seven functions of two overlays of an N64 rally game (73 to 216 instructions), each written once from the target with typed
records and then moved to 0 by one to three edits. All scores are the app's judge; each pair below differs only in the edit named.

**1. A global array's record starts at its real first member.** A loop divides two float arrays of one element,
`T[i].a[j]` and `T[i].b[j]`. The record was first declared to start at `a` (its symbol is the address the code names less 0x80).
Then the address of `a` has no offset and comes out `addu $v1, $v1, $v0`, base first, where the target has `addu $a1, $v0, $v1`,
and every pointer and counter register of the loop follows (11 register rows). Declared from the start other functions use for the
same table, with `a` at 0x70: 55 -> 0. Before tuning registers, look for a lower symbol of the same stride in the other functions'
listings (`grep` the stride's `sll`/`addu` chain). In the allocation dump the first form's pointer had a copy preference for its
base's register, so the other pointer avoided it. The library also gets there by `&T[i]->` (`global_element_arrow_member`).

**2. A loop body that writes many members of `p->arr[i]`** takes a pointer to the element at the top of the body. Target:
`addu $v0, $s1, $s2; swc1 $f20, 0x34($v0) ..` with `$s2` starting at the array's offset in the record and stepping by the element's
size. Subscripts at every store: 3495; `Elem *w = &p->arr[i];`: 0 (decomp-repair `loop_member_array_element_pointer`).

**3. `swc1 $fN` for a zero store that seems to stand alone.** A lone `x = 0.0f;` is `sw $zero`. It was the innermost target of the
chain after it: `v->x = v->y = v->z = w->a = 0.0f;`, 200 -> 0 (`zero_store_joined_to_next_chain`).

**4. A `u8` argument hoisted out of a loop as a plain `move`** (`move $a3, $s4`) where ours has `andi $a3, $s4, 0xff`: the inlined
range test's parameter was a halfword (`s16 a`; `u16` is as good), 200 -> 0. Combine drops the mask only when it merges two
conversions; a single `u8` to `s32` one keeps its `andi`. `u8` or `s32` parameters and a `u8` copy in the loop all stay at 200
or 250 (`narrow_parameter_wide_copy` finds it).

**5. RGBA5551 pixel arithmetic is bit-fields.** `d->r = s->r >> 2;` for `(v & 0x7FF) | ((*s >> 13) << 11)` and so on: written with
masks through a `u16 *`, the loop's scalar bounds are read again on every pass; 1860 with masks, 0 with bit-fields
(`rgba5551_quarter_mask_ladder_bitfields`).

**6. Also seen.** `x = c ? lo + f() % (hi - lo) : hi;` adds into the wrong register, an if/else with a store in each arm: 30 -> 0.
`r = g = b = 0.0f;` in a switch's default: 85, three statements: 0 (the innermost target of the chain gets the zero's register and
the others copy it).

Not the cause: a pad in the saved best. One best held `char dummy_frame[0x18]` to reach the target's frame. The typed source has the
right frame with no pad, and with or without `static inline` helpers for its free-and-clear blocks (both 0). The same was true of
another function's six random-offset blocks, inline or macro. Drop the pad when the function is written with records.
