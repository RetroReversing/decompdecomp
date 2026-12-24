---
title: a global copy written first and a byte temporary rank a saved address register and hoist a lui
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A straight-line function in an N64 game (76 instructions): reads a global count `idx`, fills the record tables at
`idx`, stores a second global `cur = idx`, calls, then reads `cur` back to store a flag byte into its record and pass
both records to a second call. sn-n64-281, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

The best attempt scored 685: three symbol addresses held in `$s0..$s2` had each other's registers, and the `lui` of the
flag byte's symbol came late after the call. Judged with the app's judge:

- `cur = idx;` written right after the index read instead of after the table stores: 490 from the raw address
  arithmetic source, 205 from the fully typed source.
- `flag = G;` into a `u8` local, then `rec->flag = flag;`, in place of the direct `rec->flag = G;`: the `lui` comes
  before the index arithmetic as in the target.
- Both, with the pointer table declared as `T *table[]` and subscripted, no `slot` or record pointer locals, and the
  two record stores written as struct members: 0. With `char table[]` plus casts and casted stores the same two edits
  stop at 250 to 285; each typing change alone is neutral or worse.

From the typed source `store_run_move` then `global_read_local_hoist` (prove_chain.py) reach 0 with no hand edit.

Failed: pointer locals for each symbol address, `do {} while (0)` fences around runs of statements and nested fences
for weight, which reach 160 at best (registers right, prologue order and the return value's place wrong).

One function: the register ranking explanation (statement order sets each address pseudo's live length) is a hypothesis.
