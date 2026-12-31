---
title: IDO 7.1 spatializer uses a real vector and the matched normalize ABI
kind: function
compiler: IDO 7.1 -O2 -mips1
evidence: verified
date: 2026-12-31
---

**Saved and independently verified.** Quake's `func_8003B290` matches all 97 native instruction rows under IDO 7.1 with:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

The inherited saved score was 3553. The first complete native-adapted typed test scored 0 with ordinary linking/data checks; root independently reproduced it. One fresh app trial and one ordinary suggestion then saved the exact source, header and function-specific profile. Root independently verified the saved score 0, all 97 equal rows and both full best/matched source hashes.

- Saved best and matched source SHA-256: `551d0bb4c797bf25c71d3a133b6ca7244a9c8edad15b72835af074bfca57e1ac`.
- Saved header SHA-256: `0b6af21b846a713f276f53a802682475e3e3c119fafce9f29b6ce40901224b43`.
- Fresh exact app trial: `586439f40a03da6d5004`.

No game C, ROM bytes or assets are included here. The record and local names describe observed roles, not recovered original spelling.

## Establish the objects and helper ABI

The input is the same real 24-byte spatial record established by the [wrapper's caller/callee proof](ido71-spatial-input-and-voice-parameters.md): an unread prefix word, signed volume at +4, float attenuation at +8 and three origin floats at +0xC/+0x10/+0x14. The other two arguments are actual signed integer output pointers for volume and pan. No extra argument or arbitrary prefix padding is needed.

The called helper is `vec3Normalize` at `0x8003F440`. Its complete matched definition takes **one float-vector pointer**, normalizes three elements in place and returns the original length as **f32**. A zero-length vector is left unchanged. This must not be confused with `vectorNormalize` at `0x8003FE34`, a distinct **two-pointer void** routine. An older draft had supplied a spurious second argument; the current saved draft already had the corrected helper declaration, so ABI correction alone is not claimed as the new improvement.

The saved draft still used an unused padding array and three separate float locals, passing the address of one as if they formed an array. Stack adjacency does not establish a valid three-element C object. The typed rewrite uses a real local delta vector with three initialized elements, plus genuinely used distance and dot scalars. The real vector spans native homes `0x24`/`0x28`/`0x2C` in a `0x30` frame. No unused local, padding array, volatile/register qualifier or declaration grid was introduced.

## Preserve evaluation precision and output paths

The delta is origin minus the current view origin. Normalization returns its original f32 length; multiplying that length by the record's f32 attenuation happens in **single precision first**. The resulting distance is then promoted for the **double-precision** volume expression using actual double `1.0` and the signed input volume. The final conversion truncates to signed integer. Promoting the attenuation product prematurely would change this native evaluation sequence.

A negative adjusted volume is clamped to zero and returns without writing pan. The only native caller, `func_8003B168`, checks the updated volume output and exits before consuming pan when it is zero. Thus leaving that output unwritten on this path introduces no uninitialized read; inventing an extra pan store would change the target.

For the stereo path, the normalized delta's dot product with the view-right vector and the scaling/bias by actual float `64.0f` stay in single precision before integer conversion. Stereo disabled writes pan 64. The outer non-single-player path writes volume 127 and pan 64 without reading the input record. All branches, conversions, stores and their instruction ordering were verified together.

## Evidence limits

The first complete rewrite was exact. The malformed source was not freshly judged as a controlled baseline, and the vector object, scalar roles, expression spelling and profile were not individually undone. This establishes one verified combined reconstruction, not an isolated cause, a universal compiler-allocation rule or a generated-repair regression. The source was adapted from complete native caller/callee dataflow, not asserted to be an original official implementation.

The reusable direction is to recover real vector/record objects and trust a matched callee's complete argument/return ABI before tuning stack layout. A generic rewrite would still need object-boundary, precision and caller-output-use proofs; no new repair family or library change is claimed by this entry.
