---
title: agbcc - a stored address that is the next element of the record used beside it decides which loop addresses are hoisted
kind: finding
compiler: agbcc -mthumb-interwork -O2 (GBA)
evidence: verified
date: 2026-12-29
---

A 328-instruction GBA collision loop. Written once from the listing with typed records it scored 2865 with every
statement right: one more address than the target's was kept in a high register through the loop (`mov sl, r1`), and every
saved register was shifted by one.

The source change, and the measured result (app judge):

```c
objs[i].w3C = D_03002920;                  /* a symbol of its own: 2865 */
objs[i].y -= D_03002890.y;

objs[i].w3C = &D_03002890.layers[1];       /* 0x03002890 + 0x90 is 0x03002920: 0 */
objs[i].y -= D_03002890.layers[0].y;
```

`extern Layer D_03002890[]` with `&D_03002890[1]` and `D_03002890[0].y` is 0 too.

Why, from the `.loop` dump: with one symbol behind both addresses, the second loop pass moves the first out of the loop
(savings 2, life 7) and that forces the second out too. Every move lowers the pass's threshold by 3, so the address of the
counter that follows (life 16) is no longer worth moving and stays in the loop in `r4`. With two symbols nothing is moved
before the counter's address, so that one is hoisted and takes `sl`.

How to see it in the listing:

- a literal pool word that is a bare number (`.4byte 0x03002920`) among named ones, a record's size above one of them;
- `ldr r2, =SYMBOL` right before its use and after the other operand's load: a hoisted address that got no register, loaded
  again by reload.

Failed experiments that would otherwise be repeated: a pointer local for the record (before the loop 2850, at the top of its
body 2850, in the block 3065), the counter through a pointer local (2865 to 3365), a `vu8` counter (2865), an `s8` counter
(2390, but it reads signed), `y = y - S.y`, a `do`/`while` loop and a pointer local for the element (all 2865).

One function; the mechanism is read from its dumps, not from a controlled regression. The repair list has the request
(second_symbol_as_next_record_element): a rule can't subtract two addresses.
