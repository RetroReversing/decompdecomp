---
title: A best of exactly 1 with no differing row is a switch with the wrong case labels
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: switches with a jump table (`sltiu`, `lw`,
`jr`) in an N64 game whose modules are linked without their KSEG0 bit. Every instruction agrees and the judge's only
complaint is "your data for D_00xxxxxx differs from the ROM". Agents could not read the table, so they numbered the arms
0, 1, 2, ... in the order the code has them. GCC lays the arms out in source order, so the code comes out right and only
the table shows that the numbers are wrong. No variation of the statements can help.

Reading the table: its entries are stored without the 0x80000000 bit, and it sits at the function's own ROM delta: ROM
offset = the function's `rom_offset` + (table address | 0x80000000) - the function's address. The case value is the
index plus the low bound, the `addiu` before the `sltiu`, which may stand before a `sll 16; sra 16` pair (one switch
started at 0x1A that way: read as 0, its `addiu` and shifts went missing and the score was 500, not 0). Entries shown
as "80 .." in the judge's message already agree.

The source change, and the measured result before and after (scores, the judge used): only the `case` labels, taken from
the table, the arms kept in the order of their addresses; 1 -> 0 in the app's judge for six functions of 57 to 262
instructions, each at the first submission with the right low bound. Two of them also needed an arm the C had lacked:
values the table sends to the function's end (`case 5: case 16: ... return;`) or just past the switch (`break;`).

Failed experiments that would otherwise be repeated: decomprepair `switch_table_labels` (prove_chain.py `--families
switch_table_labels`) relabels by itself, and did for four functions of this kind in the isolated judge. It needs as many
arms as the table has destinations apart from the most common one, which it takes for the default. So it offers nothing
useful when no destination repeats (a switch with no default entry in its table), when the C has empty arms for values
that go to the default, or when it lacks the arm that only leaves: relabel those by hand.

The other family, `linked_switch_labels`, was given no case rows for these tables until the report read their entries as
the loader leaves them (`switch_tables.differences`). With that it takes seven further bests from 1 to 0 by itself, where
it offered nothing before. Neither family adds a missing arm, copies an arm two switches share (the case value whose
entry points into the other switch's arm: one function needed that, 1 -> 0) or labels the middle of an arm; that is
on the repair list.

What is controlled evidence and what is one function: six verified matches in one game. Eighteen bests of 1 were
scanned there beside the first match (five of the six among them): each had the same single complaint and no differing row. The reasons the family declined were read from its
code against each table, not traced.
