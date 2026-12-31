---
title: IDO 7.1 native Controller Pak initializer, typed locals and counted loop (120 -> 0)
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

An N64 Quake Controller Pak initializer matched all 98 instructions under the profile above. This is a native
console reconstruction, not a match to official desktop Quake source: it waits for a save worker, initializes or
checks a Pak, enumerates directory entries, accounts for free pages and handles the motor-device fallback.
Game C and ROM data remain private.

The starting saved machine draft scored 1085 under MIPS II. A retained, semantically corrected MIPS I attempt
scored 25 but had an oversized frame. An older lower-scoring experiment had incremented the file index before
the SDK call; that changes which entry is queried and is not a valid improvement.

## Native contracts before allocation

Published SDK declarations were checked against the actual callees' argument consumption and output stores.
The plug mask is a byte; both file counts are 32-bit integers. The complete published `OSPfsState` is 32 bytes,
with an unsigned `file_size` member and naturally aligned fields. The target's cursor stride and field accesses
agree. `OSPfs` and `OSMesgQueue` remain opaque where this caller only passes their addresses.

The complete typed reconstruction uses five real automatic roles: plug mask, returned status, maximum-file-count
output, directory index and state cursor. It reproduces the target frame and both address-taken local homes
without padding, dummy variables or narrowed outputs. The index reaches the SDK call before its increment;
error handling and every return path are retained.

## Decisive change and measured controls

The first typed version scored 120: all registers, operands and stack slots agreed, but the loop's cursor advance
and free-page store had different scheduling. Moving both the index and cursor advances from the body into a
counted `for` loop's iteration clause scored **0**. The nonempty fixed iteration range makes the initial test
equivalent to the previous `do` loop. Only those iteration advances and their initialization moved.

All local runs used the exact judge, sequentially, with full replacement flags:

| Control | Score |
| --- | ---: |
| Complete typed reconstruction, IDO 7.1 | 120 |
| Cursor post-increment within the size read, IDO 7.1 | 120 |
| Unchanged typed reconstruction, IDO 7.1 plus `-g3` | 1130 |
| Unchanged typed reconstruction, IDO 5.3, same full flags | 120 |
| Real pending-page-count local, then advance cursor and store | 20 |
| Counted `for` iteration clause, original five locals, IDO 7.1 | 0 |

The explicit pending-count local fixed ordering but put its result in `$v0` instead of the target's temporary
register. It was unnecessary in the exact version. An app compiler trial, ordinary save and independent
verification confirmed the final complete source/header/profile pair and all 98 rows.

This verifies one function and the stated before/after source transformation. The responsible compiler pass was
not captured, so a general scheduling rule is still an observation. When a typed counted loop has only tail-order
differences, test whether its genuine iteration advances belong in the loop header before adding storage.
