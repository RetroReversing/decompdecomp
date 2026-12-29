---
title: IDO 5.3 BSP leaf loader with typed disk and runtime records
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-29
---

A 133-instruction N64 brush model loader converts 28-byte BSP leaf records
into 52-byte runtime records. The raw draft scored 4672 at its MIPS II default
and 1307 on IDO 7.1 with MIPS I. The unsigned division by a literal in `$at`,
without the explicit divide-by-zero guard seen in nearby IDO 7.1 loaders,
suggested the same IDO 5.3 profile as the companion BSP node loader.

The typed candidate divides the input byte length by the disk record size
and allocates the runtime record size times that count. Indexed loops preserve
the two signed halfword conversions for each bounding-box axis. The source
also preserves the `-1` visibility sentinel, the per-leaf surface pointer list,
and the contents guard before marking each listed surface.

The local judge and the app's exact compiler trial matched all 133 instructions
at the stated profile. A trial using the project's canonical names for the
section table, active model, hunk allocators, and endian helper also scored 0.
The app reverified and saved that exact source and per-function profile.
This is one observation for the complete typed rewrite and profile pair. The
individual effect of each declaration was not measured in isolation.
