---
title: A heading tape is C++ under IDO 5.3 (ido-5.3-ncc), one variable carries the texture coordinate and every wrapped marker offset
kind: function
compiler: ido-5.3-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

## Symptom and compiler

`aero-fighters-assaul` `func_802B5064` (649 instructions): a HUD drawer that turns a heading into a texture offset and
places eight markers, each offset wrapped at +-0x80. The same source scores **0** under `ido-5.3-ncc`, 535 under
`ido-7.1-ncc` (only registers after `sll $tN, $a3, 16; sra $a3, $tN, 16`, IDO 5.3's narrowing), 4927 under
`ido-5.3` and 5541 under `ido-7.1`. The 0 is the standalone judge's: the app that ran at the time did not have the
profile yet, so the function was still open there.

## Source change and measured result (ido-5.3-ncc)

1. `off` is ONE variable: the texture coordinate first, then each marker's offset (`off = idx - 0x20; if (off > 0x80)
   off -= 0x100;`). With a local for each use: 4958; one variable: **1767**. Set again later, it can't be substituted
   into its uses.
2. One working value for both headings (`deltaB = ..; deltaA = deltaB; deltaB = ..;`): **739**.
3. `+ 0x10U` for the second of two added constants: **121**. With `+ 0x10` the front end folds the two additions.
4. The locals in the order of the target's frame slots, those of the inner block in that block: **0**.

## Takeaway

When a long drawer differs in registers all the way through, look for a value the source kept in a variable it used
for something else before. Then order the locals by their stack slots, last.
