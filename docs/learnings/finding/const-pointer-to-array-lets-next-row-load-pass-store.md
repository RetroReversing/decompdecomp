---
title: const pointer to array lets next row load pass store
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 437-instruction N64 effect updater transforms an array of points by a 3x3 matrix read through a local
pointer to an array (`f32 (*mtx)[3]`) and stores each result through a second pointer. The target loads the
first matrix element of the second sum above the store of the first result. It also loads a float table entry
once, after the member it is added to, and reuses it for a second member.

The source change, and the measured result before and after (scores, the judge used):

- `const f32 (*mtx)[3];`: 60 to 0 (the app's standalone judge). The load no longer has to stay below the store.
- `extern const f32 T[];` with `a.y += T[k]; b.y += T[k];` written directly, not through a local: 2850 to 0 as
  the last step. The library's `const_extern_read_table` rule finds this one; `const_read_local_pointer` now
  offers the pointer-to-array declaration.
- In the same function a pointer local that walks an array (`src = items; for (...; src++, out++)`) with
  `src->y` and `src->z` gave the target's two induction pointers; indexing `items[j]` did not (3493).

Failed experiments that would otherwise be repeated:

Writing the two results through `(f32 *) out`, an inline helper storing both, and temporaries for both sums
left the order unchanged or made it worse.

What is controlled evidence and what is one function:

One function. The mechanism (GCC 2.7.2 sched.c treats a load from a const object as independent of stores) is
the one the existing const rules describe.
