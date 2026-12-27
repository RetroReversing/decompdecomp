---
title: IDO banked text draw records
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

A 64-instruction N64 text renderer appends a draw record to a bank. An
adjacent, independently matched helper shows 256 entries per bank. Each
20-byte record contains three words and three halfwords.
This renderer puts a text pointer in the first word, coordinates in the
next two, and layer, color, and alpha in the halfwords. It then copies
the text to the cursor, advances the cursor by the string length plus
one, and increments the count for the active bank.

The saved byte-offset draft scored 525. Giving the record a pointer
field, using the verified string declarations, and indexing a
two-dimensional record array as `table[bank][count[bank]]` matched all
linked bytes. Using a byte-address computation for the same typed
fields scored 95. A single record subscript
`table[bank * 256 + count[bank]]` scored 815. The array dimensions
give IDO the bank stride and the entry stride as separate calculations.

Writing the layer store before the y store in C scored 480, even though
the target schedules the layer store first. The source that matched
assigns y first. Staging the string length in a scalar local and caching
the bank for the record address independently preserved the exact match.
Adding debug flags to the successful source scored 1430.

The adjacent 63-instruction renderer uses the same layout and writes
a fixed alpha of 255. The banked source matched under the same profile
(1520 to 0). Byte-address indexing again scored 95, and moving the alpha
store above color in C scored 480. The cursor-reset routine identifies the
following text buffer exactly two 256-entry banks after the record base,
corroborating the dimensions.

The app verified the linked bytes for both banked record versions.
