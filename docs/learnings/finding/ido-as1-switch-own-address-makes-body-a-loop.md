---
title: A switch function whose own address is taken in its file (a virtual table) reads as one loop to IDO's as1, which hoists more
kind: finding
compiler: ido-5.3 and ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

The 367-instruction stage set-up method of [the cross-block limit finding](ido-as1-cross-block-hoist-limit.md): two
`(u32) (random() * K)` conversions, then a `switch` with a jump table and a `default`. Every C form left the same 14 rows:

- both conversions hoisted in the target (`lui $at, 0x4F00` above the branch, then `beql; mfc1`), plain in ours
  (`beqz; lui`);
- the default arm's `lui $a0` left in its arm in the target, moved into the switch's dispatch in ours.

The rule: `as1` does not follow the jump table. It gives the switch's `jr` an edge to **every label of the function whose
address was taken**. The function's entry has a label too. When something in the same file takes the function's address in
data (a C++ virtual table, a callback list), the entry is one of the targets, so:

- the body is a loop from the `jr` back to the entry, and the cross-block pass tries 100 blocks instead of about 11;
- `$a0`, the first parameter, is live at the `jr`, so nothing that sets `$a0` moves above it.

The source change, and the measured result before and after (scores, the judge used):

One line after (or before) the function: `static StageVirtual sStageVirtuals[] = { { 0, 0, (s32 (*)()) func } };`.
Isolated judge, ido-5.3: **1450 -> 0**. The game's data does hold this function's address in a virtual table, beside the
other methods of the class. Look there first: search the ROM for the function's address as a word.

A homemade function (one conversion, seven calls, a five-case `switch` whose `default` passes a symbol) gives both changes
under ido-5.3 and ido-7.1 when `void *table[] = { (void *) f };` is added to its file, and neither without it.

Failed experiments that would otherwise be repeated:

- Taking the address only in another function's code after it (`*p = (void *) func;`) changes nothing: 14 rows as before.
- The library rule is `ido_switch_function_address_in_table` (decomp-repair #6020). It applies only to a function with a jump
  table, since without one no `jr` reads the labels.
- How it was found, for the next case like it: `as1 -xbbdbg 4` prints the blocks, their depth, and every move of the
  cross-block pass; `cc -K` keeps the `.G` file `as1` reads, 16 bytes a record, which can be edited and assembled alone.
  Without ugen's `.livereg` records and with `$a0` live at the `jr` the target came out exactly, which said what to look for:
  a loop, and `$a0` live there. Dropping those records breaks most matched functions, so it was a symptom, not the compiler.

What is controlled evidence and what is one function:

Controlled: the homemade pair above, and a count over the game's 87 matched functions with a jump table (instructions
compared, relocations set aside): adding the table changes 21 of them and leaves 66 as they are, `setupStageMode` of the same
class among the 66. So add it only where the target shows the signs, and a match without it does not prove that the
function's address is not taken. One function: the score.
