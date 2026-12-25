---
title: Button tests of one global joined with && become one mask; separate ifs with gotos keep them apart
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-25
---

A GBA wait loop (agbcc -mthumb-interwork -O2) calls a frame wait, loads a u16 of pressed buttons once and tests three
masks in a row: `movs r0, #0xc0; ands r0, r1; cmp; bne`, then `#1`, then `#2`, `beq` back. The global's address and
the masks are loaded inside the loop.

- `do { wait(); } while (!(KEYS & 0xC0) && !(KEYS & 1) && !(KEYS & 2));` folds to one test of 0xC3, and hoists the
  address and the mask.
- The same condition in `if (...) goto poll;` hoists nothing but still tests 0xC3.
- `for (;;) { wait(); if (KEYS & 0xC0) break; if (KEYS & 1) break; if (KEYS & 2) break; }` keeps the three tests but
  adds a branch into the loop.
- Exact: `poll: wait(); if (KEYS & 0xC0) goto out; if (KEYS & 1) goto out; if (!(KEYS & 2)) goto poll; out:`

The four forms were compiled in the same 3,680-byte function, the rest unchanged between the last three.
