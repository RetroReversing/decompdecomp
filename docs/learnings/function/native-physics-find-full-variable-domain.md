---
title: Native physics iteration and full-variable string search
kind: function
compiler: IDO 5.3 -O2 -mips1 (complete per-function profiles below)
evidence: verified
date: 2026-12-31
---

Complete community native-reference cohorts use [jnmartin84/quake-64 commit
6951f2455d0c70eb6bb5527851bfb13ebafe952a](https://github.com/jnmartin84/quake-64/tree/6951f2455d0c70eb6bb5527851bfb13ebafe952a).
The owned-target correspondence and ordinary local zero results were independently
verified. Community source is not proof of the original author's C. These are
complete body/declaration/macro/API/profile cohorts, not isolated compiler causes.
No game C, instruction listing, ROM bytes or audio content is included. No extra
storage, unused role, volatile fence or fake argument was introduced.

## Exact profiles

Both use IDO 5.3. `func_80045800`:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

`func_80040864`:

`-O2 -g0 -mips1 -32 -Wab,-r4300_mul -non_shared -G 0 -Xcpluscomm -fullwarn -nostdinc -woff 624,649,838,712,516,513,596,564,594,709,807,835 -D_LANGUAGE_C -D_FINALROM -DNDEBUG -DF3DEX_GBI`

## Real physics pool and helper roles

The 134-instruction `func_80045800` is `SV_Physics`. It reads the actual pool
for self/other, initializes the entity in the for initializer and declares the
used entity pointer before its index. Full 720-byte entity and global/server
context replace fragmented views. Linking takes entity plus touch flag, client
physics takes entity plus index, and other actual physics helpers take one
entity. No argument or unused declaration was added. Earlier score-30 forms
were different bodies, not isolated declaration or global-access ablations.

## Find offsets belong to the full variable record

The 55-instruction `func_80040864` is three-argument, pointer-returning PF_Find
in `src/pr_cmds.c`. It preserves null-start pool selection, 720-byte stepping,
live-count/free checks, string lookup and the actual two-pointer integer string
comparison. Complete server/entity context accompanies native for/body order;
opaque model types appear only in pointer roles.

The field is a byte offset relative to all 660 variable bytes, not the whole
entity. Before publication an initial first-vector-subobject adaptation was
corrected to a byte view of the complete vars record. The final source digest
starts `7cd9d095`, not the earlier `fece6b` candidate. This avoids claiming that
a pointer to the first array spans later fields. The corrected source remains
exact without storage, a new field, guessed bounds checks or algorithm changes.
Valid callers supply aligned string-field offsets inside the full record;
arbitrary offsets or forged entity pointers are not made safe by byte equality.
Uncalled callback fields do not establish callback parameter contracts.

## Saved verification

| Function | Exact trial |
| --- | --- |
| `func_80045800` | `ab5ce6b66825cfbbc3fe` |
| `func_80040864` | `e5c4cd4810c96772087f` |

Each exact trial was applied by trial ID and recompiled by the ordinary save.
Read-only checks verified both saved source digests, the expected shared header
and each full compiler snapshot. An independent saved-diff reread confirmed
every row equal for each function above. Claims and the owned batch holder were
released and removed. The corrected PF_Find digest is retained where relevant;
no earlier candidate is substituted for that verified source.

Existing type, macro, role-reuse and source-order families may cover individual
steps; no generated-child success is claimed for these complete cohorts. The
gap is authenticating the actual counterpart, declarations, contracts and bounds
before judging, rather than guessing them from names, addresses or pointer width.
