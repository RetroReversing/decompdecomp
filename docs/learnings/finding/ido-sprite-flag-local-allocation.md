---
title: IDO sprite flag locals and byte argument allocation
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A sprite update tests a byte flag, may call a coordinate helper, and then tests the flag again. Two paths send the unchanged byte argument to a frame helper. The inherited source scored 1723. Correct helper declarations, typed frame records, and rereads of the shared state brought the score to 475. At that point IDO repeated an argument mask before both frame calls.

Widening the local flag value to a word while keeping its source field unsigned byte scored 30. This preserved the existing byte parameter type and field access width. It also removed both repeated masks. All six remaining differences were registers.

Two final edits worked on separate paths. One reloaded the shared object into an existing pointer local immediately before a masked field store. The other reused the word flag local for a second byte field after the first flag value was dead. Each change scored 15 by itself. Together they scored 0, and the app verified all 105 linked instructions.

Explicit argument casts, separate byte and word argument locals, and a temporary frame pointer all stayed at 475. Widening the second flag local alone scored 460. The 30-point source also scored 30 under IDO 7.1 with the same MIPS I optimization profile and its warning options. These measurements describe one function. They support testing the lifetimes of the flag and object locals when the helper signature and access widths are already established.
