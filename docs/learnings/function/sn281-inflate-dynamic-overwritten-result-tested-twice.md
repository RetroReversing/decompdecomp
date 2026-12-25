---
title: "gzip inflate_dynamic (SN GCC 2.8.1): a call result moved to a saved register and never read was tested twice"
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-25
---

A 505-instruction N64 function, saved best 5115 from m2c's draft after 58 attempts: byte refills (`lw $v0; move $v1, $v0;
addiu $v0, $v0, -1; blez $v1`), masks `0x1F`, `0x1F`, `0xF`, limits `0x121` and `0x21`, a 19-entry order table, code lengths
compared with `0x10` and `0x11`. That is `inflate_dynamic` of gzip's `inflate.c`; its table builder and callers beside it
were already matched. **Name the library first and write its published source** in the neighbours' macros and types: 1005 at the
first compile, 0 three edits later. Sizes, constants and the mark/release heap calls are the game's own.

What the published text did not give at once (app's judge; each undone alone from the exact source):

- `b >>= n; k -= n;` (DUMPBITS) in a `do { } while (0)`: without it 805. The target finishes `andi; addiu 0x101; sw 0x34($sp)`
  before `addiu $s1, $s1, -5`; the plain pair is moved up between them. A fence on the statement before it instead of on the drop
  gives the same order but other saved registers (250 against 200).
- The second table's result: the target has `move $s3, $v0` in the slot of the next `jal`, and that call's own result then
  overwrites `$s3`. It is gzip's `if ((i = huft_build(..)) != 0) { if (i == 1) { i = 0; } }` (PKZIP_BUG_WORKAROUND). Without
  the tests 200. One test alone (`if (i != 0) i = 0;`, `if (i == 2) i = 0;`, eight spellings, empty bodies too) compiles to the same
  code as none; two nested ones keep the move, whichever constants; identical calls in both arms leave the branch (690).
  Hypothesis: the branches go only after register allocation, and deleting the one in which the value dies takes its move along.
- `limit-- > 0` where the draft had `(limit -= 1, (limit > 0))`: 840. On the old best this alone was 5115 -> 4135.
- The array index and the code read from the table are one variable (`j`): with two, 2010.
- m2c's names for the bit buffer and the count swap at each drop; one name per value: 140.

The literal in the inner test (`2`, this build's "incomplete table" code) can't be seen in the bytes.

decomp-repair #5573: rules `overwritten_call_result_tested`, `bit_buffer_drop_fenced`, two sites more in
`comma_postdec_test_fold`. On the repair list: the draft's latch-flag loop with a shadow cursor (3290 -> 0), and the swapped names.
