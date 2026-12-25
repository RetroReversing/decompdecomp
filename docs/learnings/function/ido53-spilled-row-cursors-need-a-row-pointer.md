---
title: A chunk parser's long record walk: one row pointer set in the body, not repeated subscripts
kind: function
compiler: IDO 5.3 -O2 -mips2
evidence: verified
date: 2026-12-25
---

`parseCommChunkData` (N64, 549 instructions) is a sibling of `parseModelCommChunk`, in the same unit
([its entry](ido53-nested-record-walks-as-union-rows.md)). Recorded as `ido-7.1`; the exact C is `ido-5.3 -O2 -mips2
-G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul` (0; the same C is 9715 under 7.1). Written by hand from the target with
the sibling's types and spellings, its first compile scored 4779. Scores are the isolated judge's; the app recorded
the match at 0.

**Symptom.** A walk over 0x2C-byte records passes nine member addresses to calls. The target sets nine spilled cursors
before the loop, highest offset first, and one slot (`0x74($sp)`) serves both the row's address as an argument and the
row's loads and stores. With `states[i].x` everywhere, ours had ten: the row's address twice, the others in the reverse
order, and every temporary register after it one step on.

**Fix.** `st = &states[i];` first in the body, and `st->x` for every use. IDO still makes the cursors itself.

What each edit is worth, undone alone in the exact source:

| undone | score |
|---|---|
| `st` stepped in the loop header (`st = states; ..; st++`), not set from the subscript | 11992 |
| the 0x20-byte rows of the other loop subscripted, no row pointer | 2385 |
| the 0x2C-byte rows subscripted, no row pointer | 1981 |
| the fill's `for (l = 0; ..)`, though `l` is already 0 there | 200 |
| `l` zeroed after the state loop's first call, not before it | 120 |

No difference (0 both ways): the other loop's row pointer set before or after its allocation call, and a table entry
read into a local or read twice in full.

The sibling's inner rows are subscripted and exact, so this is not a rule for every walk. What to look for is the extra
cursor: two spill slots holding the same address.

The target compares the third colour with the member the first one is stored in (`w2C`), not its own (`w24`); written
"correctly" it is 1341. The bytes say so; keep it.

Not known from the bytes: the names of the size locals that fill the last two frame words (`objectsSize`, `statesSize`).

From m2c's draft (14106) decomp-repair's rules reach 0 in a fixed order, once the float constant is written as a literal
by hand (`m2c_row_subscripts_as_row_pointer` and the rules of decomp-repair #5894 and #5875). A greedy search stops at
2712, because taking the cursors out scores worse until the row pointer is in. One function is the evidence.
