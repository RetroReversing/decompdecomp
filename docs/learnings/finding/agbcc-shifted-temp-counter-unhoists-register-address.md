---
title: A halfword counter stepped through a shifted temporary keeps a register's address inside the loop
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 24-instruction screen fade: a loop from 0 to 0x20 that stores an `s16` counter to an I/O register through a
`ldr` of its address and `strh`, then calls a function. The target loads the address once before the loop into
`r5` (`push {r4, r5, lr}`); the m2c draft pushed only `r4` and loaded it inside the loop. It ends
`lsls r0, r4, #0x10; adds r0, r0, r1; lsrs r4, r0, #0x10; asrs r0, r0, #0x10; cmp r0, #0x20; bne`.

Measured with the app's judge. m2c's draft steps the counter through a temporary,
`t = (i << 0x10) + 0x10000; i = (s16) (t >> 0x10); } while (((s32) t >> 0x10) != 0x20);`: 40. Changing only the
condition to `while (i != 0x20)`: still 40. Replacing the temporary with `i++; } while (i != 0x20);`: 0, and so is
`for (i = 0; i != 0x20; i++)`. `for (i = 0; i < 0x20; i++)` compiles `cmp r0, #0x1f; ble` (350).

The library's `unsigned_narrow_local` family reaches 0 from the draft in one step (`prove_chain.py`), so no new
repair is needed. Which pass keeps the address inside the loop was not isolated (the loop pass's size threshold is
the likely one, not checked in a dump): this is one function.
