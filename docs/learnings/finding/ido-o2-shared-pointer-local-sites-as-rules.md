---
title: IDO -O2: the sites of one shared pointer local, each measured, and the rules that make them
kind: finding
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 1351-instruction HUD marker drawer (N64), matched by hand earlier
(docs/learnings/function/ido-o2-hud-marker-drawer-one-pointer-local-for-every-scan.md). One `void *obj` is reused all over
the function and the target has it in `$a2` everywhere. Here the matched C was written out without its macros, one
statement a line, which scores 30 instead of 0 (statements that shared a line no longer do), and each use of `obj` was
undone on its own.

The source change, and the measured result before and after (scores, the judge used):

Isolated `fast_judge`; "undone" is the draft's spelling, and the rule's child scores the number after the arrow.

| Use of the shared local | undone -> written | decomp-repair rule |
|---|---|---|
| three scans, `if (k[j] == 1) { obj = w->a[i]; if (obj == ids[j]) { .. } }` | 3630 -> 30 | `compared_element_into_shared_pointer` |
| a loop's test, `obj = w->a[i]; if (obj != 0 && f(.., obj, ..))` | 435 -> 30 | `tested_element_spare_pointer` |
| a call in a condition, `(obj = &w->v, in_range(p, obj))`, twice | 50 -> 30 | `condition_call_argument_spare_pointer` |
| a method table read twice, `obj = p->vt; ((V *) obj)->fn(((V *) obj)->adj + ..)` | 45 -> 30 | `cast_record_read_twice_spare_pointer` |

All undone: 7207; the first rule takes that to 470 and the third to 450. The scans one at a time from 3630: 1695, 3080,
3090, so a greedy search finds them singly too.

Two more shapes built with it, on their own functions: nine vertex sums turned round so the shared vector is second,
2585 -> 0 (`float_sum_run_shared_vector_second`, ido-5.3 -O2 -mips2,
docs/learnings/function/ido53-o2-ribbon-trail-count-local-and-spill-slots.md); a float the draft reads and nothing sets
renamed to the float another `switch` arm sets, 19 -> 0 (`uninitialized_float_from_other_arm`, with the new rule key
`unset_local`).

Failed experiments that would otherwise be repeated:

- Reading the target's register at each site was thought necessary (a Rust analysis). It is not: the rules offer all sites
  together and each alone, and the judge leaves out those the target keeps elsewhere. The loop's test rewritten in two
  other loops of the function costs 210 each.
- `nearest` finds the local for the scans (it was given the same element just before) but not for the calls: the scan in
  between assigns it again. Those need `spare_local`.

What is controlled evidence and what is one function:

One function; each number is one edit undone from the matched C, not a run from the draft. The draft (93946) also needs a
typed rewrite that no rule makes.
