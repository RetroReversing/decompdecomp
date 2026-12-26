---
title: an address computed again after its own test is a byte predicate, and `li K; slt` is a limit local (KMC GCC 2.7.2)
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Four neighbouring functions of an N64 briefing screen (85 to 376 instructions), judged by the app, all exact.

**The symptom, twice.** A table field is loaded and tested (`lhu $v0; beqz $v0`), and the block behind the branch computes the same address
again from the same two index registers, `sll`, `addu`, `lui %hi`, `lw`. And a limit is compared as `addiu $v0, $zero, K; slt $v0, $v0, $v1`
where plain C gives `slti $v0, $v1, K + 1`.

**The source.**
- `m = G1; i = G2; if (has(m, i)) { f(text(m, i)); }` with `static inline u8 has(u8 m, u8 i) { return T[m].list[i].text != 0; }` and a getter that
  returns `u16`. Without the predicate the compiler reuses the first load (1555); with it 70. Parameters of `has` typed `s32` lose the effect
  (1555 against 70).
- `s16 lim = K; if (v > lim)`, the local set just before the test: 70 -> 0. An `s32` local loads the constant two instructions early.
- The same late local inside an inlined drawer in a loop: `n = width(t); lim = 0x109; f(g, (lim - (n & 0xFFFF)) / 2 + C, ..)`, 180 -> 0. The literal
  written in the expression puts the mask first. Passed as the parameter of a nested helper it is hoisted out of the loop into a saved register
  (1031).

**Failed.** A nonzero test through an `s32` predicate or a plain `if` on the getter; the limit as an `s32` local set at the top of the
function (kept in `$s4`); the centred position accumulated in one local (`x = K; x -= n; x /= 2;`: right instructions, wrong registers).

**Evidence.** Each step is undone and redone on the matched source. Which pass keeps the address from being reused was not traced.
decomp-repair #6787 and #6833 carry the rewrites: `table_row_item_field_byte_predicate`, `compare_limit_halfword_local`,
`centred_text_drawer_inline_helper`.
