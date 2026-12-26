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
out exact, 66 closer and none farther; with the shapes added since, 62.

Compiler facts the writer relies on, each a test in `tests/test_twin_fit.py`:

- KMC GCC stores `a = 0.0f;` as `sw $zero`. Two of them written `a = b = 0.0f;` keep the zero in a float register and store
  it with `swc1`. A target with `swc1` of a zero beside an integer one asks for the chain.
- A branch-likely's slot belongs to the branch's taken path. `bnel $v0,$zero,+1; sw ...` is a whole `if (v) { store }`.
- KMC GCC's `-g` is other code (hazard nops, another order). A look-alike that stops improving without it can be
  exact with it, so the best source is built once with `-g` before the fit gives up.
- A new parameter of the right type in the wrong place builds the same instructions with other argument registers: try
  every place and keep the one with the fewest register rows.
- KMC GCC shares the ends of two `case`s as far as they are the same code. Which constant an early `return` stores is then
  in one copy of the store, and no pair of instructions says which `if` it belongs to: follow the target from each test to its `jr $ra`
  (`Flow.way_out`). Fixing the constants of two cases can merge them further than the target does; then
  `if (p == 0) { state = 0; return; } rest; break;` has to be `if (p != 0) { rest; break; } state = 0; return;` in both.
  Four constructors of one game went from 305, 1215, 1900 and 4620 to 0 this way.
- `&T[i][j * 0x5DC + 0x5A0] + 2` keeps `+ 2` as an instruction of its own and `0x5A0` in the symbol's `%lo`. `[... + 2]` folds both into the
  address, `(char *) T + i * 0x2300 + j * 0x5DC` adds the products in another order.
- Two twins share no instruction shape and sit beside the function in the ROM (`app/twin_shapes.py`): its mirror (one saves the
  globals the other restores: every assignment's sides swapped, same order) and the same routine in the other float width (types
  widened, `f` suffixes dropped, constants read from the target: 2^23 is 2^52 there). Both of the requested pairs were exact at the first
  compile. Looking at 32 neighbours costs 12 to 15 ms a function.
- An arm's last store can sit in the slot of its jump to a call another arm shares: in the C it stands before that call
  (`p->sound = 0; setMode(o, 1); break;`), though the target has it after the call's arguments. Try it on both sides.
- The order of stores in a function without branches is the scheduler's. With `-g` a rotation-matrix builder written in the target's own order
  scored 1860; its first store moved below the four of the next value was 0. Orders of its six locals all scored the same.
- A float written twice in the C is one register. Marking each to see which instruction it builds makes them two, which is other code
  and hides both: mark equal ones alike first (`0.33f` to `0.11f` in a particle update, 2345 -> 1745, then 0).
- One player's globals became every player's records: `count` and `points` of the look-alike are `T[n].count` and `T[n].points`, `n` a new
  parameter, seen as `%lo(T)` over an index scaled by the record's size (5797 -> 0 with the point's stride widened from 6 to 8).
- A `Vec3 *` parameter and three floats are the same function to its author, and two members of one type can be in each
  other's place. Both change every access at once, so each is tried whole (6787 -> 0).

Failed experiments:

- Lining stores up only by what they compute. A constructor that clears twenty members pairs well, a matrix's row of the same value
  pairs with its neighbour, and exact fits were lost. The fit now climbs twice, once per way of lining up, and keeps the closer.
- Taking a number from a pair of instructions that compute different things (`p + 0x18` beside `n - 5`): the constant is not
  the one that changed. The second climb skips those pairs.
- A larger budget for the first climb (120 and 150 compiles for 60) made nothing more exact in the sample.
- Running the repair library's 1,450 children of a near fit (350): 25 s, best child 225. The writer's own edits closed it.
