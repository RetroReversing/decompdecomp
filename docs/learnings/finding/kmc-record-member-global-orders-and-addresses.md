---
title: "Scalar extern or record member: KMC GCC orders a global's load after record stores, and keeps its address in a register, only for a member"
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

Seven functions of one overlay of an N64 rally game (60 to 213 instructions), written once from the target with typed
records. Each was exact at the first compile or a few order rows off, and the rows were decided by how a global was declared.
All scores are the app's judge; each pair below differs only in the edit named.

**1. Order.** The target has `sw $v0, 0($s2)` (a store to an indexed record) and only then `lui $v0; lw $v0, %lo(G)($v0)`; ours loads
`G` above the store and fills the slots with other steps. `extern s32 G;` lets the scheduler pass the load over a store to a
record member; as a member (`typedef struct { s32 playerCount; } RaceConfig; extern RaceConfig G;`) it can't. A counted loop
over players with the bound in `G`: 720 -> 0. The repair library reaches the same bytes with `extern s32 G[];`
(`unsized_extern_array`), or by writing the store through a plain pointer (`member_store_plain_deref`, 300 -> 0).

**2. Address.** A scalar extern is addressed in place each time. A member's address goes through a register, so cse shares it and
builds its neighbours' addresses from it (`addiu $a0, $v0, -0x2A`; `sb $v0, 0($s4); addiu $a2, $s4, 2`).
Rows of that kind say which globals are one record. When the target shares one such address and not another:
- a member stored just before a call given an array member of the same record: take the array's address first
  (`name = G.name; G.count = n; f(name, ..);`), 770 -> 0 (decomp-repair `member_array_address_before_member_store`);
- a word read before a guarded block and again in it, with two `lui`s in the target: the block was a `static inline` function,
  700 -> 0.

**3. Also seen.**
- `f(&G.cars[i].tex)` under `if (G.cars[i].tex.data != 0)`, target `addiu $a0, $s2, 0x78`: a pointer to the element declared in
  the guarded block, 350 -> 0 (`guarded_element_member_address_block_local`); set above the guard it is 623.
- `T[i].v[2] = (n < T[i].v[2]) ? T[i].v[2] - n : 1;`, `$a1` and `$v1` exchanged in every arm: an if/else with a store in each,
  495 -> 0 for eleven at once (`ternary_store_if_else_arms`). An unmasked `u16` parameter tested by `andi $a2, $a2, 1` after
  `move $t1, $a2` is what a `u16` (or `s16`) mask gives; `s32` lacks the copy (600 -> 495).
- `(v & 0x10000) != 0` as an argument is `srl; andi 1`; `and; sltu $v0, $zero, $v0` needs the masked word in a local first
  (2884 -> 1390, `two_flag_test_arguments_masked_locals`).
- `i++` inside the argument list copies the counter before the call; as a statement after the call the step is scheduled above it.

Failed: for the word read twice, `&&` or `&`, bitfields and a `do { } while (0)` round the block all stay at 700.

The order and address effects are the judge's exact bytes on two and three functions; the reason given (memory marked as part of
a record in the scheduler's alias test, constant addresses forced into a register for cse) is from knowledge of GCC 2.7.2 and was not
checked in its source here. Why the inlined block forms the address again is not known.
