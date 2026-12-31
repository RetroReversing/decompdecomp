---
title: SDK motor initializer: authentic records and an IDO 5.3 profile
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-31
---

A native motor initializer waits for controller I/O, initializes and stops a motor,
then updates three arrays of per-channel words. Its target has a load-delay `nop`
and two branch-specific `sll` results copied into a shared register. The exact
profile was `ido-5.3` with all flags:

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

The clean reconstruction uses the published SDK's 104-byte `OSPfs` record and
the actual `osMotorInit(OSMesgQueue *, OSPfs *, int)`, `osMotorStop(OSPfs *)`
and `osYieldThread(void)` contracts. Native callees corroborate the queue and
channel fields at offsets 4 and 8. The record's final two bytes are implicit ABI
alignment; no explicit padding or extra automatic storage was added.

The console's four possible controller ports do not establish this game's object
extents. The native catalog gives two `OSPfs` records and three separate eight-byte
state objects. One initializer caller explicitly counts channels 0 and 1. The
other counts up to the game's player count, whose native producers store only
1 or 2; its address-taking users only read that count. Thus the initializer's
actual indices are 0 and 1, within each two-element word array. An independent
reset routine also walks exactly two channels. Incomplete extern array
declarations preserve the original objects without assuming four entries.

The previously saved source scored 1280 and left an offset local uninitialized
on the success path. Reconstructing the complete logic with ordinary array
subscripts initializes the state on both paths. The same clean C, without any
source edits between profile controls, measured:

| Compiler | Additional flags | Local judge score |
| --- | --- | ---: |
| IDO 7.1 | none | 440 |
| IDO 7.1 | `-g3` | 1245 |
| IDO 5.3 | none | 0 |

All rows use the full flag line above apart from the named compiler and `-g3`
control. IDO 7.1 coalesced the branch-specific shift results into the shared
register; IDO 5.3 retained the target's copies. That is an observed output
difference, not a claim about the compiler pass responsible. The standalone
normal judge reported byte identity across all 60 instructions. An independent
normal check and the app's ordinary trial/save path confirmed the exact source,
header and function-specific profile; saved best and matched source agreed.

This is one verified function, with controlled same-source compiler comparisons.
Changing the compiler on the earlier malformed source was not isolated, and the
104-byte SDK extent alone is not claimed to explain the score improvement.
Neither `-g3` nor hand-written register copies should be assumed to fix a similar
case. Check authentic records, complete control flow and compiler profiles first.
The existing profile-trial workflow covers the demonstrated fix; this case does
not establish a new generic C repair. Private source, addresses and game bytes
are intentionally omitted.
