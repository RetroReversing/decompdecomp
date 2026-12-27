---
title: IDO shared halfword literal stores in a menu renderer
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

A 38-instruction N64 menu renderer installs its next callback and passes a
localized image and two signed coordinates to a draw-record writer. The
address arithmetic selects an eight-byte entry from a flat view of the
label table. The draw call takes three word arguments and two halfword
arguments.

The existing draft scored 515. Typing the callback owner, label records,
and draw prototype while retaining two separate global halfword stores
scored 615. Writing the two stores of one small positive literal as
`second = first = value;` matched all linked bytes (615 to 0). The chain
preserves the order of the two stores. IDO materializes the first address
in a register and uses one literal register for both halfword stores.
A block-local pointer to the first halfword also matched, both with a
chain and with an assignment followed by a source-level read of the
previously stored value.

Loading the comparison operand into a local before clearing the menu
flag raised the chained candidate from 0 to 125. Recasting the same
record table as rows of three shifted its address calculation and raised
that candidate from 0 to 575. Both controls used the same compiler and
flags as the match.

The scores are controlled source variants for one function. The app
verified the linked bytes of the flat-table chained version before
recording the match.
