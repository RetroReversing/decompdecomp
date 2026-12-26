---
title: IDO 5.3 reuses a masked countdown across calls without a declared local
kind: finding
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-26
---

A 40-instruction N64 state callback decrements a byte counter, tests whether it is still
positive, and passes its low byte to two calls. The target masks the value into `$a1` in the
branch delay slot, saves it at `0x20($sp)` over the first call, and reloads it for the second.
The surrounding frame is 0x28 bytes.

The saved source scores 462 under the default IDO 7.1 MIPS II profile and 4 under IDO 5.3
with MIPS I flags. The `flag_temp_inline` repair removes the declared masked copy and
writes the mask where the calls use it. The compiler still shares the value across the
calls and uses the target frame and stack slot. This source scores 0.

The first callee's matched definition takes one argument. Removing the source's second
argument along with its prototype parameter also scores 0, even though the generated
code keeps the mask in `$a1` across the call. The app saved the verified one-argument source
and alternate profile. The comparison covers one function.
