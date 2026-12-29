---
title: KMC GCC 2.7.2 sprite drawers, colour bytes loaded above the packet run and a call argument with its own default
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

Two neighbours of the drawer in `kmc-sprite-drawer-argument-words-and-narrow-member-compare.md`, called through the same
table with a block of argument words (`s32 *args`). Written with `{ Gfx *g = CURSOR++; g->w0 = A; g->w1 = B; }` for each
display-list packet, both were exact under the app's judge after one change each to a first draft.

**128 instructions, 3880 -> 0.** The target loads the primitive colour's three bytes (`lbu $a0; lbu $a1; .. lbu $a2`)
before the first packet's `sw`, and the packets' constants start at `$a3`. Read inside their own packet the loads stay
below the earlier packets' stores (2601). As `u8` locals set above the whole run: 0. From the saved best:

| edit | alone |
| --- | --- |
| the three bytes as `u8` locals above the first packet | 1160 |
| `d = X; .. d = Y; f(a, d); return 0;` as two guards, each with its own `f(a, X); return 0;` | 2636 |
| a command word kept in a local written as the literal | 4000 |
| the first two | 180 |
| all three | 0 |

The guards show in the target as `bnez .. work; lui; addiu; jal; nop; j end` with the work last: cross-jumping merges the
two calls there, where one call through a local puts the work first.

**84 instructions, 2435 -> 0.** The call's sixth argument is `height * n`, with `n` an argument word that defaults to 1.
The target stores the fifth argument (`sw $v0, 0x10($sp)`) before it loads the word, loads the record's pointer again
for the height, and tests with `beql $a1, $zero; li $a1, 1` before one `mult`. Each
spelling of the factor, with everything else exact:

- `height * (n ? n : 1)`: 490, the product goes into both arms, one of them with no `mult`.
- `n` set and tested in statements above the call: 1125, the test comes before the fifth argument. With the width in a
  local too 1375, with width and height 1265.
- a `static inline` helper that defaults its parameter: 1575.
- the test inside the argument, `height * ({ s32 v = n; if (v == 0) { v = 1; } v; })`: 0.

From the saved best, which wrote the packets at `t + 0x0`, `t + 0x8`, .. and published `CURSOR = t + 0x8; ..` in a batch
below:

| edit | alone |
| --- | --- |
| packets on a typed cursor, `Pkt *g = CURSOR++` | 870 |
| the same with a `void *` cursor stepped in each block | 8090 |
| width, height and factor written in the call | 2295 |
| packets and the call's arguments | 945 |
| packets and the halfwords as `((u16 *) p)[1]` instead of `*(u16 *) ((char *) p + 2)` | 1265 |
| all three | 0 |

decomp-repair #8155 has the four missing steps as rules: `packed_colour_bytes_above_packet_run`,
`shared_tail_argument_arms_to_guard_returns`, `batched_cursor_steps_typed_postincrement` and
`defaulted_factor_and_size_reads_into_call`. With `single_use_inline` they take both saved bests to 0. Before them
`prove_chain` over every family stopped at its cap of 400 judged variants, at 3685 and 1970.

Why the statement expression keeps the order is read from the output, not from a compiler dump; the source may have had
a macro there.
