---
title: Fill-rectangle drawer: `u8` colour parameters and SDK packet macros on a global cursor (260 -> 0)
kind: function
compiler: KMC GCC 2.7.2 (gcc-2.7.2-kmc), -O2 -G0 -mips3 -mgp32 -mfp32
evidence: verified
date: 2026-12-26
---

What the function looked like: a 158-instruction N64 drawer that appends display-list packets to a global cursor and
fills one rectangle from a record of four halfwords, with a colour passed as four components.

The source change, measured by the app's judge:

- The four colour parameters are `u8`, not words the draft masks with `& 0xFF`. Alone the change stays at 260; with a
  `do { } while (0)` fence the draft carried also opened, 260 -> 20. The fence opened alone: 345.
- The packets written as the SDK's macros on `gDispListCursor++` (`gDPPipeSync`, `gSPTexture`, `gDPFillRectangle`),
  the colour as `GPACK_RGBA5551`: 20 -> 0.

Failed experiments: about 400 single and paired edits of the 20-point draft (`prove_chain`) found nothing; the packet
form was the missing piece, not a spelling.

What is verified: the exact bytes, one function. The rule `m2c_colour_word_parameters_u8` proposes the first step.
