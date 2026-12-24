---
title: shared quotient local across digit pairs
kind: finding
compiler: gcc-2.7.2-kmc -O2 -g
evidence: observation
date: 2026-12-24
---

A 299-instruction scoreboard loop (N64, gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g, the app's judge): three
`d = t[k] / 10 + '0'; t[k] %= 10;` pairs, a `!= -1 && ==` test choosing a row height, and a table read through a `u8`
member.

- One quotient local shared by the three pairs (`q = t[k] / 10; d = q + '0'; t[k] -= q * 10;`): 2160 -> 705 (4035 ->
  2565 without `-g`). A local per pair changed nothing.
- `if (v == -1) { B; f(); } else if (v == 1) { A; f(); } else { B; f(); }`: 5492 -> 60.
- The member read into a local ahead of the preceding float literal store: 60 -> 0.
- `-g` (empty delay slots are not a tell here): 1820 -> 60 with no other change.

Rules: shared_quotient_digit_pairs, sentinel_value_ladder_call_per_arm, held_member_table_index (decomp-repair #5413).
Evidence is one function.
