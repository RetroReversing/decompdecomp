---
title: IDO -O2 keeps two base registers for one symbol with no .noalias between them when the second index has a masked zero subtracted; MIPSpro 7.2.1's C++ front end does it from plain member arrays
kind: finding
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

A 94-instruction N64 setter, a five-case `switch` whose cases 1-4 each store a word, three bytes and a byte in one global
record. Order rows only: the target has `lui $v0; addiu $v0; lui $v1; lbu; lbu; lbu; addiu $v1; sw 0x28($v0);
sb 0x2F($v0); sb 0($v1); sb 1($v1); sb 2($v1)`, with `$v1 = $v0 + 0x2C` built from its own `lui`/`addiu`. The saved source
gave the three bytes a symbol of their own and scored 480: the first two stores came right after `addiu $v0`.

**Why.** For two registers holding addresses of different symbols ugen writes `.noalias $3,$2`, and as1 then schedules
freely. Deleting only that line from the `cc -S` output and assembling it by hand (`as0`, `as1`) gives the target's
order. So both bases come from one symbol; but written that way in C, uopt folds the second into the first.

The source change, and the measured result (isolated judge, then the app: 0):

| cases 1-4 | score |
|---|---|
| `p = G; ..; D[0] = r;` (two symbols) | 1680 |
| `p = (u8 *)(0 + (s32)G); ..; D[0] = r;` (saved) | 480 |
| `p = G; ..; q = &G[0x2C]; q[0] = r;`, or `G[0x2C + 0] = r;` | 2640 |
| `q = &G[0x2C + (a & 0)];` | 2640 |
| `q = &D[0 - (a & 0)];` (two symbols) | 1680 |
| `q = &G[0x2C - (a & 0)];`, `a` any of three parameters | **0** |

`(a & 0)` is scaffolding, not the original source. Hypothesis: the subtraction hides the constant from uopt until it has
chosen its bases, and ugen folds it afterwards; that was not checked in the compiler.
decomp-repair's rule `ido_second_base_masked_zero_index` (#5578) writes all four cases in one child: 480 -> 0.

**What the original probably was.** The same function written plainly as C++, one struct with the word, `u8 colour[3]`
and the byte as members and no locals, assembles to the target's 94 instructions (relocated fields masked) with the
MIPSpro 7.2.1 C++ front end (`edgcpfe`, EDG 2.29, Mar 1998) in front of IDO 7.1's uopt, ugen and as1. That front end takes a
separate address for each member array. IDO 7.1's own `edgcpfe` (`ido-7.1-ncc`) does so too and gives every case body right, but
it never makes a jump table (tried 5 to 300 dense cases), so it scores 1975. MIPSpro 7.2.1's makes one from **four** dense
cases on (3 to 6 cases tried: 3 chains, 4 to 6 table) for `int`, `long`, `char`, `short` and unsigned `char`/`short` selectors,
and never for a 32-bit unsigned selector, which stays a chain at every count; so the exact C++ above needs an `s32` selector.
Four is the threshold that `ido-four-case-switch-never-a-jump-table.md` found in no IDO build; this front end was not among
the ones it lists. It is installed as `mipspro-7.2.1-cxx`, a front end only; the per-function profile `mipspro-7.2.1-ncc` runs it, as its
local native companion (Apple Silicon), in front of IDO 7.1's back end.
One function matched this way; that the whole game was built with it is a hypothesis.

Failed experiments that would otherwise be repeated:

- extern, static, defined, initialised, `const` and `volatile` declarations of the globals, 18 of them with 5 of the other
  symbol and 13 pointer forms; `#pragma weak` (ignored for an extern);
- integer casts of either base (480 at best), empty `if` and `do {} while (0)` fences (480), all 120 store orders;
- other zeros in place of `(a & 0)`: `a * 0`, `a % 1`, `a - a`, `a ^ a`, `a * 2 * 0` (none exact in any of 78 placements);
- about 26 flag sets on ido-7.1 and ido-5.3.

What is controlled evidence and what is one function:

The `.noalias` line (edited alone in the assembler input) and the score table are controlled. The masked zero is one
function, four switch arms, one compiler and flag set.
