---
title: IDO WESS active-sequence listing needs the native sequence layout and source locals
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

Quake's active-sequence-number listing at `0x8004f328` walks 24-byte sequence records, collects distinct
sequence numbers in a caller-provided integer array, and stops after visiting the active count. The saved
candidate scored 740 under its current profile. A fresh app trial and the subsequent ordinary suggestion both
reported an exact match using:

`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

The source identity lead was `wess_copy_all_seq_num_active` in the reconstructed
[DOOM64-RE WESS source at commit 205d765a8e1fa129899cc8be9558358f3a8c6c76](https://github.com/Erick194/DOOM64-RE/blob/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64/wessapit.c).
It supplies meaningful local roles and the loop's structure, not proof of Quake's original declarations. The
native target establishes the 24-byte stride, the active flag in the first header byte, the signed halfword
read at offset 2, and the active count and sequence table pointer at master offsets 4 and 24. The public header
calls the sequence number unsigned; the target's `lh` instead requires a signed halfword for this reconstruction.
The first four bytes can be represented by named flag and play-mode bitfields followed by that halfword; this
view preserves the offsets rather than inventing extra storage. The remaining record members follow the public
WESS layout. Whole-program consistency of such a view should still be checked before applying it elsewhere.

| Local candidate and control | Score | Difference |
| --- | ---: | --- |
| Saved candidate under the full IDO 5.3 profile | 400 | Used a word at offset 8 for the sequence number instead of two `lh` instructions at offset 2. |
| Native layout with the saved loop and no artificial local array | 2 | Correct instructions and register assignments; stack frame was `0x28` instead of `0x38`. |
| Public routine's actual iterator, count and list-pointer local roles with native widths | 5 | Correct frame and instructions; one `addu` had its operands reversed. |
| Same source with indexed list assignment | **0** | Byte-identical locally and exact in the app's fresh profile trial. |

The indexed assignment and explicit list-pointer assignment are equivalent for the valid output buffer and
counts that this routine handles. Their different `addu` operand order is an observed source-form effect in this
case, not a proven general IDO rule. The real iterator and list-pointer locals also gave the target frame without
adding an unused array. The public source's narrow scan counters were not copied: the target loads the driver
limit as a word and decrements it without byte truncation. No fake arguments, globals, padding, or candidate-owned
data were introduced.

This is one verified function match, not a controlled compiler regression test. The intermediate scores compare
different source structures, so they do not isolate a single compiler pass. The app saved the exact trial's source, header and profile together. An independent read-only check confirmed
matched score 0, equality of all 59 instruction rows, and identical best and matched source SHA-256
`4f944d9d26c3100380ef5aa50495a109aa3a85817431c748cf869e52e11a2ee2`. The saved exact source and complete
local instruction diff remain private.
