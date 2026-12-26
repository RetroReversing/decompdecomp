---
title: IDO keeps fixed-point product registers when the low chunks stay signed
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-26
---

A 24-instruction N64 fixed-point helper splits both signed inputs into a shifted high word and a masked low byte. The target masks both high words before shifting either, then evaluates the product as two subtotals. Naming those masks and subtotals as separate locals reproduced the target's schedule and register assignment.

The signed low chunks are in the range 0 through 255. Their cross products with the signed high chunks, the low-by-low product, and the second subtotal fit in signed 32-bit integers. The high-by-high product, its left shift, and the final sum use unsigned arithmetic to preserve the MIPS low word without signed overflow. Conversion back to the signed return type uses IDO's 32-bit representation.

The app judge recorded 375 to 0. With the same operation order, declaring both low chunks unsigned and casting every product to unsigned scored 45. Keeping both low chunks signed and using unsigned arithmetic where the 32-bit word can wrap scored 0 with either signed or unsigned storage for the first subtotal. Replacing arithmetic high-word shifts with division by 256 added bias instructions and scored 750. A separate reference check covered boundary values and 10,000 randomized input pairs.
