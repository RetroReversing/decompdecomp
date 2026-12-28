---
title: A blended table entry held in the result local takes r3; the loaded key then takes r0
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

The function scales a value by a table entry chosen by the distance between two keys. With a fraction argument it blends
the entry with the next one, then divides the product by a global. Every branch difference was gone; only registers
differed: the target loads the key with `ldrb r0`, keeps the byte parameter in `r3` and ends every arm in `muls r3, rN`.

## The rule

global.c hands out the lowest register that is free for a value over its whole life. In the target the result is in `r3`,
so something must hold `r2` while it is live. The table's address does: it is in `r2` in the blend's arms, where the first
entry is still needed for the second read. So the first entry and the result are one local:

```c
if (arg1 >= key) {
    freq = up[arg1 - key];
    diff = up[arg1 - key + 1] - freq;
} else {
    freq = down[key - arg1];
    diff = freq - down[key - arg1 + 1];
}
freq = p->base * (freq + ((u32) (diff * fine) >> 8));
```

With a `u16 lo` for the entry the result never meets `r2` and takes it. The draft hid this by using the result's local for
the key as well, which put the result in `r3` for another reason and swapped the key with the byte parameter.

## Measured (the app's judge)

| C | old_agbcc | agbcc |
|---|---|---|
| draft (one local for key and result, `u16` entry) | 45 | 85 |
| key in its own local | 105 | 135 |
| and the entry in the result local | 270 | 310 |
| and the table read by name, not through a local set on the line before | 5 | 45 |
| and the parameter first in `arg1 != key` | 0 | 40 |

The first two steps look like losses, so a greedy search stops at the draft. About 40 one-edit variants by earlier
agents never went below 45. The best under the app's own profile is 40: this function needs the old_agbcc profile.

The repair is decomp-repair's rule `thumb_table_blend_base_in_result_local` (draft to 5 in one child), then
`equality_operand_swap`.
