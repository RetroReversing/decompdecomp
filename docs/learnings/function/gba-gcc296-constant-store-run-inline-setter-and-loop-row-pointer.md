---
title: A run of constant stores through an inline setter, and a loop's row address in the record pointer (GBA, GCC 2.96)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fno-strict-aliasing
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 182-instruction save loader of a GBA cartridge, with a
copy in the ROM's second half. It fills a record, checks a header, clears four rows in one loop and copies four in another. Flags as
above. The saved best was 10940, built from integer casts.

The source change, and the measured result before and after (scores, the judge used; isolated judge, then an app trial that was
applied, and the app recorded 0 for the function and its copy):

| C | score |
| --- | --- |
| typed records, globals by symbol, one pointer local for the record, the copy loop with two walked pointers | 550 |
| and the last four constant stores through `static inline void Set(Card *c, s32 a, s32 b, s32 d, s32 e)` | 115 |
| and the clear loop's row address in the same record pointer: `p = G; p = (Card *)((u8 *)p + i * 0x20); f(p->rows, 0, 0x20);` | 0 |

The last edit without the setter is 305.

- Setter: the target has four constants in r1, r3, r2 and r7 and then four `str` in a row. Written in place, each constant is set once
  and used once, so `update_equiv_regs` (local-alloc.c) moves it beside its store and they share r3. Locals set before the
  stores change nothing: they are moved as well. The inline's parameters stay in front under 2.96.
- Row pointer: a pseudo that lives in one block and dies once is allocated by local-alloc, and the record pointer, with nine
  references, goes ahead of the -1 and takes r2. Set again in the loop, it belongs to two blocks, so global.c places it after the
  block-local constants and it gets r0, which the loop wants too.
- `-fno-strict-aliasing`: with strict aliasing the two pointer globals' stores sink below the record's (825 at best).
- A pointer local for the game record, one for each block that uses it: without strict aliasing the global is otherwise read again
  after each store.

Failed experiments that would otherwise be repeated:

- Every order of the stores, constants in locals, one local shared by several constants: 535 at best under a scratch GCC 3.0.
- The clear loop as `p = G; f(p->rows[i], 0, 0x20);`: the shift takes r0 and the pointer another register.
- Every order of the setter's parameters and stores (576): 685 at best while the pointer stayed in one block.
- The matching C is 305 under the scratch GCC 3.0, so the inline and the shared pointer may be what 2.96 needs and not the
  original's C.

decomp-repair #5799: `thumb_constant_store_run_inline_setter` and `thumb_loop_row_address_in_record_pointer` reach 0 from the 550 source
in either order.

What is controlled evidence and what is one function: each row undoes one step of the match. The allocation order was read in the
compiler's `.lreg` and `.greg` dumps and in GCC 3.0's local-alloc.c, not in 2.96's own source.
