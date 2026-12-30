---
title: A post-increment's copy too late beside a guard's compare needs a once-set pointer in the guard's block
kind: finding
compiler: SN GCC 2.7.2 build 0001 (sn-n64-272-0001-as0004) -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-30
---

What the function (or case) looked like and the exact compiler and flags:

An 87-instruction N64 song start: `id = serial++;`, then `if ((u32) s->tab < 0x400)` around a loop that relocates the
header's words, `p = (s32 *) &s->tab; for (i = 0; i < n; i++, p++) { if (*p != 0) { *p += base; } }`. The target copies
the old serial at once (`addiu $v1, $v0, 1; move $s5, $v0`), loads the member into `$v0` and has
`addiu $v1, $s2, 4` (the pointer) in the guard's `beqz` delay slot. Ours had `move $s5, $v0` in that slot, and the
member's load in `$v1`.

The first scheduler works from the end of the block and boosts an instruction that sets a register set exactly once. The
compare's load can't go in for three cycles, so the once-set values fill them, and the copy of the post-increment was
taken as one of them. The copy's `$v0` then stayed live across the load. What the target had there was another once-set
value: the loop's pointer. A pointer stepped with `p++` is set more than once and gets no boost; one that is indexed is
set once. The delay slot shows which one it was: what stands there may come from before the branch.

The source change, and the measured result before and after (scores, the judge used):

    p = (s32 *) &s->tab;
    if ((u32) p[0] < 0x400) {
        for (i = 0; i < n; i++) { if (p[i] != 0) { p[i] += base; } }
    }

75 -> 0, accepted by the app's judge. decomp-repair rule `tested_member_pointer_above_guard_indexed_loop`.

Failed experiments that would otherwise be repeated:

- The stepped pointer set above the guard: 385, the guard reading `*p` or the member alike. The indexed loop with the pointer still set
  inside the guard: 195. Indexed and above the guard, but the guard reading the member itself: 120 (two loads swapped).
- A local copy of the parameter (`base = (s32) data;`) in the block does fill the slot and moves the copy up, but it
  takes a register of its own: 235.

What is controlled evidence and what is one function:

One function. The schedule was read from the `sched` dumps of the 75, 235 and 385 versions; the compiler's own source is not
public, so the boost is GCC 2.7.2's `birthing_insn_p` by its behaviour.
