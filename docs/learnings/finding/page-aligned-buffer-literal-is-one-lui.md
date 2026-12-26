---
title: a buffer on a 64 KB page cleared through one stepped lui is a literal address
kind: finding
compiler: SN GCC 2.7.2 (sn-n64-272-0006) -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An N64 memory-card menu, 651 instructions, clears a frame buffer at 0x80300000 in two loops. The target is
`lui $v1, 0x8030; L: sw $zero, 0($v1); ...; addiu $v1, $v1, 4`. The listing shows it as `%hi(spriteSheetBase)`,
`%lo(spriteSheetBase)($v1)` and, for the step, `addiu $v1, $v1, %lo(D_80300004)`. An earlier worker took that last operand for a
fault of the target's symbols and stopped. It is only a label: the splitter paired the step's 4 with the `lui`. The judge
compares linked bytes, so the label never mattered.

With an `extern u32 buf[]`, the loop's pointer starts from a symbol and takes two instructions (`lui $v0; addiu $v1, $v0, %lo`). A
literal whose low half is zero is built by one `lui`, in the register that is then stepped.

The source change, and the measured result before and after (scores, the judge used):

`buf[i] = 0;` -> `((u32 *) 0x80300000)[i] = 0;` in both loops: 810 -> 0 (fast_judge under the profile, then `suggest`). The
decomp-repair rule is `page_buffer_clear_literal_base` (#6204).

Failed experiments that would otherwise be repeated:

None: it was the first spelling tried. The library's `proven_buffer_address` offers no child here.

What is controlled evidence and what is one function:

One function, two loops. The rule reads the `%lo(D_80300004)` step in the target, so it only fires where the listing shows it.
