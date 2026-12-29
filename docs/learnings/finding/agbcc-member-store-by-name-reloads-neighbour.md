---
title: agbcc reloads a record's member after its neighbour is stored by name, not through a member pointer
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-29
---

A 164-instruction GBA sprite tile upload (three DMA copies, a loop over parts) holds the address of an `s16` member in
a register (`adds r3, #0x60`), compares through it, stores through it, and then loads a word member of the same
record again: `strh r2, [r3]; ldr r0, [r1, #0x64]; ands r0, r4`. Ours kept the value loaded before the store.

The source that matched (verified, the app's judge, score 0) reads through the pointer and stores by name:

```c
last = &o->lastFrame;
frame = o->frame;
if (fresh || frame != *last) {
    o->tile = o->base & mask;
    o->lastFrame = frame;
    dst = ((o->base & mask) << 5) + VRAM_TILES;
```

Controlled, from that matched source with the isolated judge:

- `*last = frame;` for the store: 2279. The second `o->base & mask` is then the first one, so the mask local loses its
  register, a stack slot goes and most registers move: a large score for one missing reload;
- the member by name in the compare too, no pointer: 425;
- under old_agbcc the matched source scores 2359.

That cse's alias test tells a member store from a scalar one is a hypothesis; the scores are measured. The repair is
decomp-repair's rule `thumb_member_pointer_store_by_name` (#7891).

Also from this function: a DMA register pointer declared inside each copy's own block (the SDK macro's shape) gives the
target's `adds r5, r2, #0` before the loop, where one pointer shared by all copies uses `r4` throughout.

Two palette loops of the same game (91 and 57 instructions, `for (i = first; i <= last; i++)` over `u16` colours) needed
the entry read in each mask, `r = pal[i] & 0x1F; g = (pal[i] & 0x3E0) >> 5;`: with it held in a `u16` local they score
165 and 555, without it 0 (rule `thumb_element_read_at_each_mask`). There a drafted `if (i <= n) do { } while (i <= n);`
scores 500 where the `for` is exact.
