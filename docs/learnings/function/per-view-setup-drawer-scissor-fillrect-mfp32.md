---
title: per view setup drawer (viewport, scissor, fill rect, matrices) typed with SDK macros, -mfp32
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-24
---

What the function looked like: a 245-instruction N64 loop over a linked list of view records. For each it builds a
matrix (a 64-byte identity copied into the frame, three rotations, the translation row), then writes F3D packets
(viewport, clear geometry mode, texture off, perspective normalise, optionally a fill-mode clear with scissor and
fill rectangle, three matrix loads) and publishes the cursor. A 4.0f is loaded once into `$f20` from the pool.

The source change and result: the recorded best was an m2c draft of byte-cursor stores (6440 under this profile).
A plain typed rewrite was 0 at the first compile: `Gfx *gfx` local read from the global, one SDK macro block per
packet on `gfx++`, `mtx = identity;` as a struct assignment, `for (p = head->next; p != NULL; p = p->next)`, the
scissor written as `(int)((float)x * 4.0F)` fields. The same source scored 35 under the function's `-mfp64` profile:
the target's singles use even float registers only, so it is an `-mfp32` object.

Failed experiments: `gfx_packet_postinc_cursor`, `global_command_run`, `block_move_struct_assign` and
`gbi_loop_cursor` give no child on the m2c draft.

What is controlled evidence and what is one function: one function, exact in the app's judge.
