---
title: A window frame's two sprite loops: a constant that must get no register, and a loop's edge in r0 (GCC 2.96, GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fno-gcse -fno-strength-reduce
evidence: verified
date: 2026-12-25
---

A 185-instruction Thumb function that draws a window's frame from sprites: four corner entries written one after the other, then
two do-while loops, one along the top and bottom edges and one along the sides, each clamping its last step. Every register is in
use and three values live on the stack. The typed C is exact under a scratch GCC 3.0 at plain `-O2`; the saved best under GCC 2.96
was 16030. The app recorded 0 for the function and for its copy at another address, each with the flags above for itself only.

Each step below is one lever; the scores are the app's judge where there is one, else (a, b) is the number of differing lines
against the target's listing, raw and with registers renamed.

| step | GCC 2.96 |
| --- | --- |
| best of a statement-level search over spellings and fences | 830 |
| `0x2000` in a one-member record (`H f; f.v = 0x2000;`), so the head and the first loop share one halfword register | (66, 18) |
| the first loop's limit computed inside it (`lim = right - 8;`), so both loops share one register for the global's address | 600 |
| the entry offset `0x20C` in a local set first of all, and the loop's `0x202` written `k - 0xA` at both stores | (69, 9) |
| `f.v = 0x2000` set again after a fence, the limit back before the loop, and `k` declared before `m = -8` | (22, 8) |
| the fence moved up to the fourth entry | (18, 4) |
| the loop counters stored through a union | (14, 0) |
| the second loop's limit in a local of its own, and its edge from a copy of `x + w` taken between `right - 8` and `\| 0x1000` | 0 |

What the dumps (`cc1 -da -fsched-verbose=5`) say, in the order it mattered:

- **A constant the target builds in a scratch register at its use has no register of its own.** The target writes `0x20C` into r0,
  spilling the value there, then gets `0x202` by `subs r0, #10` (reload's move2add). Under 2.96 that needs a pseudo with a
  `REG_EQUIV` constant that no pass gives a register, so reload rebuilds it. Local allocation gives registers by references over
  length, so the constant has to be the longest-lived, least-used local of its block: set before everything else, last read by the
  insns hoisted out of the loop. One insn decides it: at the same length as the global's address (106 and 106) the lower pseudo
  number won and the address lost its register; declaring `k` before `m` made it longer and it lost instead.
- It is still given a free high register for a while. Global allocation takes that back only for a pseudo that finds none left and
  has a better ratio, so the value that should end there has to be allocated last. Setting a constant local again to the same value
  keeps its equivalence and doubles its live length, which moved `f` behind the two parameters. The second set leaves no code. It
  must stand after a fence or cse1 removes it.
- **A `do { } while (0)` fence is a scheduling barrier too.** The second scheduler makes the insn after a loop note depend on all
  before it and all after it depend on that insn. So put the fence where the target's order already divides, not where it is
  needed first; here it holds the assignment `bottom = top + h - 8;` before the fourth entry.
- **A register preference is inherited through a death.** `edge = right - 8` in the second loop's preheader is where `right` dies,
  so global allocation merges `right`'s preferences into `edge`'s: r5, from `right - 8` in the head. A copy (`span = right`) made
  after that subtraction prefers the register of the sum (r2), which is taken, and the edge falls to r0. Placed one statement
  later the sum is live across the load of `0x1000` and r0 and r1 change places over the whole head.
- 3.0 makes all six halfword stores depend on the counter's store at the loop's end, 2.96 none. The priorities were equal, so
  the scheduler's last test, the number of dependents, moved the `orrs` up. A store through a union has alias set 0.

Failed experiments that would otherwise be repeated:

- The constant as a literal in the address (`p + 0x20C`): `p`'s cheapest class becomes `STACK_REG`; (165, 83) at best.
- `k -= 0xA` in one local: no equivalence left, and it takes r6 from the loop's flag.
- One local for `0x20C` and the second loop's edge, or for the first loop's `bottom | 0x2000` and that edge: each has the right
  conflicts, but the first takes r4 and the second is split again by cse or zero-extends `f.v`.
- 729 spellings of the first loop's stores (plain, through an address, volatile) without the union: the `orrs` stayed.
- 2,040 orders of the statements before a fence that holds the whole head: two copies into high registers stay swapped.

decomp-repair: `thumb_loop_counter_store_through_union` (180 -> 0 on the finished C with plain counters).
`thumb_loop_limit_step_constant_local` covers the `m = -8` step. The constant without a register and the inherited preference are
written down here only: both depend on live lengths a rule cannot count.

The table is one function. The allocation order, preferences and dependences were read in the dumps and in 2.96's
`local-alloc.c` and `global.c`. All of it is levers for GCC 2.96, not the original's C, which was probably built with GCC 3.0
([gba-gcc-296-near-misses-are-gcc-30](../finding/gba-gcc-296-near-misses-are-gcc-30.md)).
