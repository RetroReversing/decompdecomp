---
title: IDO vector placement can change without requiring an unused local
kind: finding
compiler: IDO 5.3 / IDO 7.1 -O2 -mips1
evidence: observation
date: 2026-12-31
---

A 91-instruction N64 adaptation of published
[W_FireSpikes](https://github.com/id-Software/Quake-Tools/blob/master/qcc/v101qc/weapons.qc#L622)
needed actual direction and origin vectors. The first typed reconstruction also retained the reference
source's unused entity local, `old`, between those vectors. Seven stack-offset differences remained.

The declaration relationship can be illustrated with this **generic, uncompiled sketch**, not a measured
reproduction or extracted candidate C. These declarations represent function locals; the body is omitted:

```c
float first[3];
void *unused;
float second[3];
```

With the function body fixed, moving the existing pointer declaration after both arrays and then omitting
it produced these separately judged results:

| Declaration order | Profile | Score |
| --- | --- | ---: |
| direction, published unused `old`, origin | IDO 5.3 MIPS I | 7 |
| Same unchanged source | IDO 7.1 MIPS I | 237 |
| direction, origin, published unused `old` | IDO 5.3 MIPS I | 0 |
| direction, origin; unused `old` omitted | IDO 5.3 MIPS I | **0** |

Complete profiles:

- IDO 5.3: `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`
- IDO 7.1: `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

All four runs kept the 0x48-byte frame and direction-vector home unchanged. Under 5.3, moving the pointer
declaration raised the origin vector by four bytes and removed exactly those seven stack-offset rows.
Omitting the pointer afterward preserved that layout and the complete exact instruction sequence.
The unchanged 7.1 control additionally had six register differences and two extra halfword sign-extension
instructions. **Neither the moved-pointer nor omitted-pointer source was tested under 7.1.**

The clean saved source omits `old`: no unused local, reserved home or padding is required. Its declaration
in the published reference explains the control's provenance, but does not establish an original N64
variable's identity from a stack slot. No compiler pass or allocation mechanism was inspected, and this
one-function comparison does not establish a general declaration-layout rule or original compiler identity.

The app independently verified and saved all 91 instructions at matched score 0: exact compiler trial
`0705657646a196dccf5b`, repair example `1228360647113`. Private source hashes and the declaration-only diff
are retained with recovery request `1798681535-37e6`; private C, assembly and ROM data are not reproduced here.
These are measured source controls, not a synthetic regression test.

Read this alongside the existing [array declaration-depth measurements](ido-frame-array-below-earlier-declarations.md)
and [canonical-source/profile controls](ido-retest-canonical-source-after-profile-change.md), preserving each
entry's compiler/profile and causal limits rather than adding an unused local to fit a frame.
