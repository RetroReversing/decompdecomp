---
title: ori $a1, $zero, 0xFFFF in two delay slots of a compare tree is a switch's default written first, on a u16 local (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 292-instruction N64 object update loop. A halfword is looked up in a compare tree (`slti $v0, $v1, 0x1A; beqz; slti $v0, $v1, 0x18; beqz;
beq 0x14; beql 0x17` and `beq 0x2F; beq 0x71`) and each arm sets the argument of one call. How to read it:

- `slti 0x1A` then `slti 0x18` with one arm between them is a case with two labels, `case 0x18: case 0x19:`.
- The default's constant stands in the delay slot of the last `beq` and of a `j`, and there is no copy at the end of the tree: the
  `default:` is the first arm in the source.
- `beql $v1, $v0, end; li $a1, 8` in the tree, with an identical arm `j end; li $a1, 8` among the others: two labels share the arm
  (`case 0x17: case 0x2F:`). Two arms with the same value score 40 instead of 0.
- The constant is `ori .., 0xFFFF`, so the local and the parameter are `u16`. `s16` and `-1` give `addiu -1`, 1300 worse.
- An inner `switch` on a global with cases 0, 1 and a default is in source order (0, 1, default). As `if`/`else` GCC folds the last two values
  into `sltu; negu; andi; ori` (1260); the other five orders score 220 to 1260.

Also in that function: `beql $v1, $zero; li $v1, 1; ..; subu $v1, $v0, $v1` is a ternary (`t = p->time == 0 ? 1 : now - p->time`), not an
`if`/`else`; a pointer picked up in three separate blocks is a local of each block (one function-level local moves the loop's object to
another saved register); `(v < G) && (v != 0)` with `v` a local folds into `sltu; and` where the member read twice keeps two branches
(405 -> 0); three words loaded, then three stored, is a record assignment.

6391 -> 2961 by the switch alone, then the older families to 0. Rule: `m2c_case_range_tree_value_switch` (decomp-repair #6728).
