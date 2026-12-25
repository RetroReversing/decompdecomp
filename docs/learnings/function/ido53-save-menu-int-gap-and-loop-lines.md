---
title: IDO 5.3 -O2: an int variable for a leading float constant, table structs assigned inside a condition, and i = 0 on the do line
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A save/options menu drawer in an N64 flight game (`aero-fighters-assaul` `func_802CADF8`), rewritten from the target with
typed menu and option records under `ido-5.3` (was `ido-7.1`). Saved best 20990; 0 in the local judge (compiled, linked at the real address, compared with the ROM).

- Clamps through value locals: `t = p->track; v = t < 0x1A ? t : 0x19; p->track = v;`.
- A volume table copied to the frame as a struct *inside* the condition:
  `(t1 = TABLE, t1.v[idx]) >= 0.0f && (t2 = TABLE, t2.v[idx]) <= 1.0f`.
- `gap = 0x8B; draw(gap, gap + 85.0f * level, ...)` with `gap` an `s32` puts 139.0f first; reusing `gap` for the later
  5/10 pixel gap raises its register priority: 130 to 60 (a separate local for the width: 135 to 130).
- `i = 0; do {` on one source line, with `y -= 0x12; i++;` last in the body: 60 to 0 (as1 orders the loop's `bne` and
  the `sw` in its delay slot by line).
