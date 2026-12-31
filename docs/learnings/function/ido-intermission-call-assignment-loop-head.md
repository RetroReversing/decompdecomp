---
title: IDO call-assignment loop test kept at the head
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: controlled
date: 2026-12-31
---

A native N64 counterpart of public QuakeC `execute_changelevel`
(`Quake-Tools/qcc/v101qc/client.qc`) matched with IDO 5.3 using:

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
```

A complete typed reconstruction scored 1615 with both this profile and IDO 7.1
using the same flags plus `-woff 649,838,712`. It used a camera-position pointer,
a real local player iterator, the native entity fields and helper contracts, and
the native intermission constants. It differed from the public VM routine where
the target itself did, including the iterator's null sentinel and disabled think.
The historical saved machine draft scored 1785; an older, different draft with an
explicit head label scored 265. Neither historical source was the control below.

Only this loop-control group changed in the complete typed source:

```c
while ((player = next_player(player, type)) != 0) {
    /* unchanged body */
}
```

became:

```c
for (;;) {
    player = next_player(player, type);
    if (!player) break;
    /* unchanged body */
}
```

The app's standalone linked judge measured **1615 -> 0**, byte-identical, with IDO
5.3. The app diagnostic then verified exact bytes and its supported suggestion path
saved the source, header and function-specific profile together. The recorded
summary and read-only source hash agreed with the exact candidate.

In the failing build the call appeared once before the loop and again at its foot,
with a conditional backedge. The target and exact candidate had one call at the
head, a zero-result exit and an unconditional backedge. The failing build also
hoisted the camera's origin address into an additional saved register, growing the
frame from the target's 0x30 to 0x38. These are observed consequences of the source
change in this case; the responsible IDO pass was not established. This does not
prove that all call-assignment while loops should be rewritten or that another
profile will behave identically. No head-loop IDO 7.1 control was run.

The existing JSON rule `ido_while_step_tail_for_break` concerns a related loop
shape, but requires a tail counter step and a branch-slot store witness. It does
not cover this call-assignment test. A proposed JSON rewrite of just the header
reproduced the exact child byte for byte in an offline Python-regex check; that is
not rule-engine validation or a new judged result. The available rule-check binary
predated `asm_matches`, which current existing rules already use, so the proposed
rule and private before/after evidence were queued for a builder using a recent
binary. No Rust was compiled during matching, and no runtime code changed here.

All game-derived source, assembly and detailed receipts remain private. No padding,
new dead locals, volatile accesses or inline assembly were used.
