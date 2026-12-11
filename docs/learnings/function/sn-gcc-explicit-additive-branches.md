---
title: Explicit additive branches in SN GCC
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: controlled
date: 2026-12-11
---

A 32-instruction N64 routine chose between two offsets added to the same
integer parameter, then used the narrow result in a shared tail. The saved
candidate assigned a default and overwrote it under a field test.

```c
pick = input + 7;
if (M2C_FIELD(state, s32 *, 8) == 0) {
    pick = input + 9;
}
```

The working source assigned the result explicitly in both arms and inverted
the condition so the former default came first.

```c
if (M2C_FIELD(state, s32 *, 8) != 0) {
    pick = input + 7;
} else {
    pick = input + 9;
}
```

The app's ROM judge scored the default-and-override form at 15 and the
explicit branches at 0. This is a controlled comparison on one function
with the same compiler, flags and surrounding C. The compiler pass
responsible for the changed layout remains unverified.
