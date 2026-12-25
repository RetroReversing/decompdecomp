---
title: IDO -O2, loops over parallel arrays of one object share a counter, a vtable pointer in $v0 with its object in $v1 is one local for every call, an array inside the object keeps the base first (m2c draft to 0)
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
families: unset_result_assigned_from_call, m2c_register_counter_suffix_merge, m2c_counter_cursor_do_while_for, m2c_virtual_calls_one_vtable_local, ido_byte_pointer_stride_row_address, ido_spill_home_order
---

What the function (or case) looked like and the exact compiler and flags:

A 309-instruction N64 boss update: a virtual call that fills a frame matrix, three counted loops over the object's part records
(0x194 and 0x1A0 bytes, `sll`/`subu` strides) each guarded by a float of a parallel array, then four `if`s that each build a matrix
of their own through two virtual calls. Judged exact under `ido-7.1` and `ido-5.3` (same flags); the best C-only text scored 56 as
`ido-7.1-ncc`. The saved best had stood at 3178 through 32 attempts.

The source change, and the measured result before and after (scores, the judge used):

Typed C written from the target (records, a `for` a loop, prototypes from the callees' matched C, `f32` for a callee whose own
matched C returns nothing but whose `$f0` is stored after the call) scored 111 at the first compile (`fast_judge.py`, and 0 in the
end, confirmed by the app). Then:

- **`lw $v1, 0xC($s3); lw $v0, 0xD8($v1)` before a virtual call where ours has the object in `$v0` and the table in `$v1`:** the table
  pointer is one local for all these calls, `vt = v->vt; vt[2].fn((u8 *) v + vt[2].off, m);`, set again for each (103 -> 1; a local
  a block, or `v->vt` written out, leaves the 20 register rows). The calls whose object is a call's result (`$v0`) keep theirs in `$v1`.
- **Frame:** the object pointer as one local instead of one a block takes 8 bytes off (111 -> 103), and the locals declared at the
  function's head, the table pointer's word between the first two matrices, put every slot right (1 -> 0).

From m2c's untouched draft the library now gets there alone: 3528 -> 1061 -> 631 -> 126 -> 26 -> 11 -> 0, the six families above in order.
Before three of them were widened (decomp-repair #5802) it stopped at 620. What each is worth:

- the float result of the callee declared `void` (3528 -> 1061);
- `var_s0` and `var_s0_2` as one counter (1061 -> 631), then the three m2c loops as `for`, the cursor formed from the counter,
  `p = obj + (i * 4)` (631 -> 126). Without the shared counter the `for`s alone give only 656;
- the table pointers of `$v0` in one local (126 -> 26);
- **`addu $s2, $s3, $t8; addiu $s2, $s2, 0x300` where ours has `addu $s2, $t8, $s3`:** the array starts inside the object,
  `&((u8 (*)[0x194]) (p + 0x300))[i]`, not `p + (i * 0x194) + 0x300` (26 -> 11);
- the four matrices' frame words (11 -> 0).

Failed experiments that would otherwise be repeated:

- m2c's three byte cursors under one name: worse (1061 -> 1266).
- The three part pointers under one name, or `&p[i * 0x194 + 0x300]`: no change.
- A table pointer declared in each block: no change (111).

What is controlled evidence and what is one function:

One function. The loop rule leaves a cursor that is passed on as itself alone: a matched SDK routine whose `u8 *` steps beside
the counter got worse with the `for` form (4346 -> 4929). Each draft step was scored alone and with the others; that one local reaches `$v0` because its web spans all the calls
is a reading of the output, not of uopt's source. Which of the two C compilers built it can't be told from this function.
