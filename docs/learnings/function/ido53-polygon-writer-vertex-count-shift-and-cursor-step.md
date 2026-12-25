---
title: IDO 5.3 -O2 display-list polygon writer: a vertex count shifted, not multiplied, and the cursor stepped from the global
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 179-instruction N64 function that sends a list of vertices as triangle fans, up to 16 vertices a batch: seven two-word
packets through one global display-list cursor. The project profile was ido-7.1, where the best was 3915. The signs of 5.3
were a halfword start and count narrowed through a fresh temporary and moved back (`sll $t5, $v0, 16; sra $t9, $t5, 16; ..
or $t5, $t9, $zero`).

The source change, and the measured result before and after (scores, the judge used):

Written from the SDK macros (`{ Cmd *g = cursor++; g->w0 = ..; g->w1 = ..; }`), under ido-5.3 with `fast_judge.py`: 2094 on
the first compile, 520 with the second vertex address as below, 0 with the count set before the start in both arms of the
first `if`. Applied in the app: matched. The same C under ido-7.1 is 3260. One edit at a time from the exact source:

| edit | score |
|---|---|
| `((n - 1) << 4)` as `((n - 1) * 16)` in the vertex command's length byte | 2215 |
| `(u32) &buf[start] + 0xE0` as `&buf[start + 14]` | 1624 |
| `(u32) &buf[start] + 0xE0` as `&buf[start] + 14` | 1086 |
| `g = cursor++` as `g = cursor; cursor = g + 1` | 806 |
| one packet pointer for the function, not one a packet | 754 |

- The product: uopt distributes `(n - 1) * 16` to `(n << 4) - 16` and shares `n << 4` with the byte count beside it. It
  leaves the shift alone (`addiu $t8, $v0, -1; sll $t9, $t8, 4`).
- The address: the target adds one constant, `0x800000E0`, to a sum shared with the packet before. Only an offset added after
  the pointer became a word is folded into the `0x80000000` that makes it physical.
- The cursor: `cursor = (u8 *) cursor + 8` does what `++` does (806 -> 15 on m2c's draft after its other steps). What
  matters is that the step reads the global and not the packet's pointer.

m2c's untouched draft goes to 0 by rules (decomp-repair #5820), under ido-5.3: 4441, `incremented_operand_scale_shift` 2991,
`store_tail_into_arms` 1731, `m2c_global_cursor_step_from_itself` 1385, `guarded_do_mid_step_for` 365, `statement_slide` 15,
`m2c_temps_written_in_place` 0.

Failed experiments that would otherwise be repeated:

- On m2c's draft with one temporary shared by all packets: worse in each combination tried (806 -> 1202, 15 -> 754).
- `global_packet_typed_postincrement` as the first step instead (3840): that chain stopped at 2010.

What is controlled evidence and what is one function:

One function, edits judged one at a time. How uopt treats the product is read from the instructions, not from the compiler.
See also ido-o2-strip-sender-global-packet-postincrement.md, the strip sender of the same file.
