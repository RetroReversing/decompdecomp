---
title: IDO 7.1 NCC: an array element stored through an inline method returning this takes $v0, the scaled index $v1 (95 -> 0)
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

An aim-target finder of Aero Fighters Assault (314 instructions, the profile above). It checks the player, an object
embedded in the world and a loop over an array of object pointers, makes a virtual call on each (`lw $v0, 0x1A0($v1);
lh $t0, 0x60($v0); lw $t9, 0x64($v0); jalr $t9`), and appends the ones in range to three parallel output arrays.

The source change, and the measured result before and after (scores, the standalone judge; the app then accepted 0):

- Typed C stalls at 5616 (`ido-7.1` and `ido-5.3`). As C++ with a class and real virtual calls: 1103, then 0 with the
  edits below. Each score is the exact source with that one edit undone.
- The virtual call on the embedded object through an inline accessor, `world->getBoss()->getMtx(m)`, so NCC does not
  call the known method directly: 1045 without it.
- The range limit chosen in both arms, `if (f(x)) limit = 500.0f; else limit = range;`, not a default set first: 1030.
- The angle in two statements, constant first, `delta = angleDelta(a, b); delta = 57.29578f * delta;`: 30 as one
  statement.
- The two matrices declared after the scalars: 13 with them first.
- The element of the last append stored through an inline method that returns `this`: 95 without it, registers only. The
  target loads the element into `$v0` and scales the index in `$v1` (`lw $v0, 0x6EEC($s0); sll $v1, $s3, 2; addu $t0,
  $t8, $v1; sw $v0, 0($t0)`); a plain `out[count] = world->targets[i];` puts the index in `$v0`, here and in the append
  before it.

```cpp
struct Vehicle { ... void *getObject() { return this; } };
...
outTargets[count] = world->targets[i]->getObject();
```

`finding/ido-inlined-getter-result-makes-v0-busy.md` describes a related effect in C. The two inline accessors are
inferred from the code the compiler makes; their names are made up.

The library reaches 0 from m2c's untouched draft (12873) with the rules of RetroReversing/decomp-repair#5908: up to 5815
as C, then `cpp_vtable_slot_calls_as_virtual` and `ido_unit_as_ncc_unfolded_double`, then 2401 -> 385 -> 170 -> 59 -> 3
-> 1 -> 0 under the C++ profile. The first append must count up from the variable (`out[n] = x; n++;`, not m2c's
`n = 1; *out = x;`).

Failed experiments that would otherwise be repeated:

- The two-statement product does not help the C form (5586 under `ido-5.3`): C keeps the first parameter in a saved
  register where the target reads it back from its home at every use.
- `m2c_same_definition_float_webs_one_local` is only a proposal: on 12 drafts of matched functions 3 scored better with
  it, 3 the same and 6 worse.

What is controlled evidence and what is one function:

One function. Undoing only the `this` method brings the register rows back (0 -> 95). The source is exact under both
`ido-7.1-ncc` and `ido-5.3-ncc`, so it does not tell the two releases apart.
