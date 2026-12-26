---
title: what a matched look-alike lacks is written from the target's own expressions, in the look-alike's names
kind: finding
compiler: gcc-2.7.2-kmc -O2 [-g], sn-n64-281 -O2
evidence: controlled
date: 2026-12-26
---

After its numbers, names and members are fitted (look-alike-fitted-by-its-own-compile.md), what is left between an open function
and an 80-97 % look-alike is mostly a statement: another sum stored, a store under a guard, a guard with one test more, a parameter or
a returned value more. `arch/mips_flow.py` reads each store, call, test and result of the target as an expression over
its parameters, loads and calls, across branches; `app/twin_statements.py` writes the ones with no counterpart in the look-alike's own
names. In two samples of 180 matched functions in all, treated as open (four N64 games, every donor another function), 55 instead of 49 came
out exact, 66 closer and none farther.

Compiler facts the writer relies on, each a test in `tests/test_twin_fit.py`:

- KMC GCC stores `a = 0.0f;` as `sw $zero`. Two of them written `a = b = 0.0f;` keep the zero in a float register and store
  it with `swc1`. A target with `swc1` of a zero beside an integer one asks for the chain.
- A branch-likely's slot belongs to the branch's taken path. `bnel $v0,$zero,+1; sw ...` is a whole `if (v) { store }`.
- KMC GCC's `-g` is other code (hazard nops, another order). A look-alike that stops improving without it can be
  exact with it, so the best source is built once with `-g` before the fit gives up.
- A new parameter of the right type in the wrong place builds the same instructions with other argument registers: try
  every place and keep the one with the fewest register rows.

Failed experiments:

- Lining stores up only by what they compute. A constructor that clears twenty members pairs well, a matrix's row of the same value
  pairs with its neighbour, and exact fits were lost. The fit now climbs twice, once per way of lining up, and keeps the closer.
- Taking a number from a pair of instructions that compute different things (`p + 0x18` beside `n - 5`): the constant is not
  the one that changed. The second climb skips those pairs.
- A larger budget (120 and 150 compiles for 60) made nothing more exact in the sample.
