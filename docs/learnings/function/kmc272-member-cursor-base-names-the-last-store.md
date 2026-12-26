---
title: A record loop's second cursor starts at the member the source stores last; m2c shows the scheduler's order (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 181-instruction N64 routine: a segment packet, a look-at matrix, a billboard rotation matrix, then a loop that ages 0xB8-byte
particle records. Saved best 5571, exact at the fifth typed compile (1965 -> 645 -> 430 -> 430 -> 0).

The loop in the target steps two pointers, `$s1` (the record) and `addiu $s0, $s1, 0xa0`, reads the members at `0x12`, `0x14`
and `0x16($s0)`, stores `sw $a1, 0x0($s0)` before `sh $v0, 0x14($s0)`, and fills the skipping branch with the step (`bnel;
addiu $s0, $s0, 0xb8`). m2c writes both cursors and that store order. The source is one record pointer:

```c
for (i = 0; i < n; p++, i++) {
    ...
    p->left -= dt;     /* +0xB4 */
    p->last = now;     /* +0xA0: written last */
}
```

- **The base is the last address in the loop.** loop.c's `record_giv` puts each new one at the head of the list and `combine_givs`
  bases the others on the first (docs/learnings/finding/gcc-27-loop-address-base-order.md), so `$s0 = p + 0xA0` says the
  store to `+0xA0` was written last; the scheduler moved it above the `subu`/`sh` pair afterwards. In m2c's order the base is
  `p + 0xB4` and every offset in the loop differs.
- **`p++` before `i++`** in the `for` header puts the reduced copy's step first, where the branch's slot takes it (430 -> 0).

Controlled, on the saved best with its other faults fixed (1151): the loop over one cursor 2100, with the step first 1670, with
the store last 900, both 470. So a greedy chain never enters it. decomp-repair rule `m2c_member_cursor_loop_base_store_last` offers
both together, from the `goto` form and from m2c's draft.

The other edits, each a step down by itself:

- `v = f(e); if (v != v) { v = f(e); }` with `sqrt.s; c.eq.s; bc1t; jal f` in the target: a rename gave GCC's own `sqrtf` the
  retry's name. `__builtin_sqrtf(e)`, 2681 -> 2336 (rule `sqrtf_nan_retry_same_callee`).
- A packet at the top whose cursor is published at the function's end: `{ Packet *g = gfx++; ... } ... *arg0 = gfx;`, 1520 -> 300
  (rule `m2c_loaded_packet_published_postinc`, its second site).
- A `f64` read once and kept in `$f22` across a call is a literal (`3.14159265358979323846`): an `extern f64` is loaded again after
  the call. A matrix stored member by member is one record, not a scalar global an element (`swc1 $f26, 0x0($a0)`, 300 -> 0).

With the three rules `prove_chain` goes from the saved best to 0; without them it stopped at 1340.
