---
title: IDO 7.1: carry an independent secondary counter in the for step
kind: finding
compiler: IDO 7.1 -O2 -mips1
evidence: controlled
date: 2026-12-31
---

A 99-instruction N64 visual initializer reached score 120 with the correct operations,
registers, stack offsets and branch displacements. Only a secondary counter's increment
was scheduled early. Moving that existing increment into the outer `for` step, after the
primary counter's step, made the same source byte-identical under IDO 7.1:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

This generic synthetic C illustrates the source change; it is not extracted game C:

```c
int phase = 0;
for (row = 0; row < rows; row++) {
    output[row].shade = phase % bands;
    phase++;
    for (axis = 0; axis < 2; axis++) {
        output[row].sample[axis] = sample_value();
    }
}

/* After: only the existing increment moves. */
int phase = 0;
for (row = 0; row < rows; row++, phase++) {
    output[row].shade = phase % bands;
    for (axis = 0; axis < 2; axis++) {
        output[row].sample[axis] = sample_value();
    }
}
```

The counter was an ordinary automatic `int`, its address never escaped, and nothing after
its original increment read or wrote it before the next iteration. The intervening calls
could not observe that local. The header's existing step did not depend on it. Moving the
step preserved signed remainder behavior, random-call order and all field writes. These
conditions matter: a global or escaped counter, a later read, or a control-flow exit that
skips the new step would require separate reasoning.

The 120-point parent was measured under both IDO 7.1 and 5.3 with the same flags; both
scored 120. Under 7.1, the isolated change moved one `addiu` from before the component
loop's first call into the outer branch's delay slot. A `nop` traded places with it; the
72-byte frame and all 99 operations stayed unchanged. No compiler-pass or original-source
variable identity is inferred from that scheduling result.

The parent was recorded by app trial `bed244cefe162cf3e562`. The exact child was independently
verified by app trial `6435460474287b0ad4f4`, saved with its header and profile, and checked
against the persisted full source hash and matched score 0. The trial-save path had no cached
`last_diff`; no additional saved-diff compilation is claimed.

Earlier typed cursor-based attempts had scored 660 and 780. Reconstructing the complete
published declaration group, structured loops and native constants together reached 120.
That combined reconstruction does not isolate any one of those earlier changes. The
controlled result here is only the increment movement from 120 to 0.

The repair in [decomp-repair #8715](https://github.com/RetroReversing/decomp-repair/pull/8715) extends the existing
[`counted_for_cursor_step_to_header` JSON rule](https://github.com/RetroReversing/decomp-repair/blob/main/rules/counted_for_cursor_step_to_header.json).
Its previous non-tail site accepted a flat intervening run; the added site checks a narrowly
bounded integer-counter shape with an independent braced tail. Its generated child was
privately checked byte-for-byte against the measured exact source, without another compiler
run. Public validation uses synthetic positive and rejection cases; no game-derived C,
target bytes or raw compiler intermediates are published here.
