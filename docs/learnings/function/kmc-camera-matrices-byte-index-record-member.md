---
title: A byte index loaded again after every packet word, and floats passed by `lw`, are members of one record (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 209-instruction N64 function under `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2` that sends a projection and a view
matrix, each double buffered: `guPerspectiveF`/`guLookAtF`, `guMtxF2L(mf, &m[idx])`, a matrix packet with the physical
address, `osWritebackDCache(&m[idx], 0x40)`. Two signs in the target:

- the byte index is loaded by name (`lui; lbu %lo(D)`) after each packet word is stored, and again for the next call;
- float globals passed in `$a1..$a3` are loaded there directly (`lw $a1, %lo(D)`), with no `lwc1; mfc1`.

The source change, and the measured result before and after (scores, the judge used):

m2c's draft (the saved best) scored 6844. Written once with the SDK's calls and one-line packets
(`{ Packet *_g = gfx++; _g->w0 = A; _g->w1 = B; }`), judged with fast_judge:

| source | score |
|---|---|
| every global a scalar extern | 5220 |
| the four floats passed in registers read as words, `*(s32 *) &D` | 2565 |
| that, and the index a member of the record that holds the matrices | 0 |
| all of them plain members of that record, no casts | 0 (submitted, byte-identical in the app) |

A scalar cannot alias a store to a struct member, so with a scalar index the load moves above the packet's first word and
the shifted index is shared with the next call. In calls.c an argument whose `rtx_cost` is above 2 goes through a pseudo
(a float register, then `mfc1`) under `-fexpensive-optimizations`; that a member's address costs less than a
scalar's is a hypothesis from the result, not read in the source.

From m2c's draft the library does it with one new rule: `scalar_global_read_as_record_member` 4969,
`m2c_loaded_cursor_packet_arms` 3210, `byte_global_index_read_padded_member` (decomp-repair #7015) 1150,
`typed_record_loops` 0.

Failed experiments that would otherwise be repeated:

- The index as a one-member record at its own address: 2060. Its address goes into a saved register, held through the
  function; the member must lie past the record's start.
- `do { } while (0)` around each packet: 5465, against 5220 without.
- `-O1 -fschedule-insns -fschedule-insns2` and `-O2 -fno-expensive-optimizations` give the `lw` arguments and score lower
  with the scalar source (4705, 4700), but lose the shared matrix addresses: the profile is plain `-O2`.
- `(u32) p - 0x80000000` keeps a subtraction; `(u32) ((char *) p - 0x80000000)` folds it into the symbol (5900 -> 5220).

What is controlled evidence and what is one function:

The scores are of one function; the unchanged compiler and flags make each row a controlled comparison of the source.
