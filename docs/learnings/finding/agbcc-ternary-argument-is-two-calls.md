---
title: agbcc: an argument picked before one shared call can be two calls in an if/else
kind: finding
compiler: agbcc -mthumb-interwork -O2 (GBA)
evidence: verified
date: 2026-12-25
---

`ldr r0, =A; b 1f; ldr r0, =B; 1: bl f; ...str r0, [r1]` reads as `p->spr = f(c ? A : B);`. In a 401-instruction
spawner with four of these, that spelling left the target's `y` on the stack instead of r12, the shared global's address
split over two registers, and a reused state value unspilled: 17260, and permuter fences only reached 14186.

Written as `if (c) p->spr = f(A); else p->spr = f(B);` at all four sites, the function matched (17260 -> 0, app judge).
The compiler joins the equal tails again, so the call sites look the same either way; only the registers of the whole
function tell. Changing one site alone gave 15820, 17260, 22470 and 24630, so change them together.

The rule `thumb_ternary_argument_call_into_arms` (decomp-repair #5612) proposes it, all sites at once and one by one.
