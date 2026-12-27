---
title: Direct member index keeps an unaligned record address outside the branch
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-27
---

A 39-instruction N64 menu state update uses a signed halfword to index a
byte flag table and a record table with a 120-byte stride. It uses the flag
to choose between a sentinel and a word at byte 10 of the record. The target
forms the record pointer ahead of the branch and reads the word with
`lwl` and `lwr` at offsets from that pointer. The profile was
`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.

The typed source restored the record's layout, the two branch values and
the callback arguments, improving the inherited score of 2170 to 1955.
Using the same selector local for both subscripts put the record address
arithmetic inside the branch and folded the field displacement into the
symbol. The existing `single_use_inline` repair replaced only the record
subscript with the direct signed member read while keeping the local for
the flag subscript. There are no intervening stores or calls. The linked
result still loads the selector once, forms the record base before the
branch, and reads the word at the expected byte offsets. The app verified
score 0.

Changing the selector width or spelling the unaligned access with a byte
pointer left the typed source at 1955. Reversing the branch reached 1905.
The original typed layout reached 1217 at `-O1` and 2280 with `-g3`.
The existing repair found the exact source in the 75-candidate proof under
the active profile, without a new rule.
