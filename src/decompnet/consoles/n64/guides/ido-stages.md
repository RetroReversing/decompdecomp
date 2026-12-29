# IDO: which stage decided it (-O2)

Condensed from the IDO 5.3 matching handbook of the Top Gear Rally decompilation (jeff-strutb/brally,
`docs/tgrally/decomp/IDO-HANDBOOK.md`, CC0), measured there with `-O2 -mips2 -G 0 -Wab,-r4300_mul`. Not re-measured
with the app's packs.

Order: frame first (size, saved registers, local and spill slots), then structure ignoring register names, then
allocation, and only then the residue.

| Only difference | Stage |
|---|---|
| Frame size or home offsets | declarations, front-end temps, uopt spill slots |
| Operand order of `+`, `*`, compares | front end |
| A value in another uopt register (v0, v1, a0-a3, t0-t5, s0-s8) | uopt colouring |
| Reloaded from its home in one, kept in a register in the other | uopt splitting |
| t6-t9 or f4-f10 shifted by one | ugen's temp ring |
| Two adjacent instructions swapped, or one moved across a branch | as1 |

## Frame and front end
- Every declared local gets a slot, top-down in declaration order, used or not; block-scope locals sit below.
- One frame word too many with every slot matching: a call nested in a call's arguments, or a ternary inside a
  comparison. Hoist it into a local.
- `x += e`, `x = x + e` and `x = e + x` differ (`+=` loads x last). `a < b` and `b > a` load in different orders.
- Literals are distinct by spelling (`0.0f`, `0.f`, `.0f`), each with its own register priority.
- A callee declared `int` that returns nothing keeps v0 live and forbids it to others; one argument too many claims a3.

## uopt
- A variable is one live range: reusing it drags the value onto its register. Disjoint arms that need different
  registers declared their own block locals.
- Priority grows with uses and shrinks with live range; ties go to what appears first in the code. Naming a value early
  (then propagated away) reorders colouring at no cost.
- Saved registers cost more the more basic blocks a function has.
- `r << 2` keeps `r` as the loop counter; `r * 4` is strength-reduced. An `unsigned` index sum stops reduction.
- Pointer stores alias globals; indexed-global stores do not, so `T[n].f` and an element pointer differ in CSE.

## ugen and as1
- One extra temporary anywhere shifts every later t-register. `if (a - b)` uses one where `if (a != b)` does not, and
  a redundant `& 0xffff` uses one.
- The then-arm is laid out first: branch polarity shows the source.
- as1 breaks ties by source line, lowest first: statements on one line can issue in reverse.
- A function whose forever loop needs `.align 5` must sit at the same offset mod 32 as in the ROM.

## Statements that emit no code
| Statement | Effect |
|---|---|
| `t = expr;` never used, before expr's first use | numbers expr earlier for register ties |
| `(v \| 0)` | keeps a compare operand from being a plain variable |
| `if (x) {}` | keeps x live to that point, splits the block |

Write them as plausible compiled-out debug lines, mark them `/* FAKE: why */`, and try real code first.

## Very large functions
Over `-Olimit`, IDO skips uopt: no strength reduction or CSE, locals in the frame, `register` locals in s0, s1 in
declaration order. Compile without `-w` to see the warning.
