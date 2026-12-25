---
title: A cartridge table declared const keeps a read entry across stores (agbcc)
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-25
---

What the functions looked like: two GBA movement checks (46 and 143 instructions) that add entries of two small ROM
tables (`x += dx[dir]; y += dy[dir];`). The target loads an entry once where the draft loads it again, or in another
register, as registers and one or two extra instructions.

What decides it: cse forgets a plain `extern u16 T[]` entry at a store that may alias it. A read from a `const` object
is marked unchanging (RTX_UNCHANGING_P, set by the declaration), and survives the store. Nothing can store to a
cartridge address, so the program is the same.

Measured, with `const` taken out of the matching C and put back by the rule: 4 -> 0 differing instructions in the first,
2 -> 0 in the second. The repair is decomp-repair `thumb_rom_table_const` (#5608); `const_extern_read_table` is the MIPS
one, where const lets a load move above a store in the scheduler.

What is controlled evidence and what is one function: the edit is controlled in both; the pass is read from the output
and from GCC's aliasing rules, no dump was compared.
