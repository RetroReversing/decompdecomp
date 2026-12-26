---
title: A quotient per arm, its merged `subu` read as a second sign correction, and a compare returned from each arm
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 38-instruction N64 test of elapsed time in frames, dividing by 60 or 50 as a global says. Both arms end in the
division's own `subu $v0, $v0, $v1` (`mult; mfhi; sra; sra 31; subu`), merged by cross-jumping, so the draft kept the sign
word in a local and subtracted it after the join: `(q - s) >= n` with `q` already a finished division (135, one `subu`
too many).

Source change (the app's judge): the second subtraction and its local dropped, 135 -> 105, register rows only, `$v0`
and `$v1` exchanged in both arms. Then the compare and `return` written in each arm, the test the other way round:
`if (G == 0) { return (t - H) / 50 >= n; } return (t - H) / 60 >= n;` -> 0. With one local for the quotient that local
lives across blocks and gets `$v1`, because the shift of the narrow parameter has `$v0` in the last block; with a return
in each arm the quotient is local to its block. The same source with the test not inverted has the arms swapped (1290).

Failed: a compare result local set in each arm or a `?:` of the two compares 210; the elapsed time in a local, or the
division done in place, 545; one division by `(G != 0 ? 60 : 50)` 1625 and 1855; `if (..) return 1; return 0;` 505.

Controlled: from the saved best decomp-repair `quotient_sign_word_subtracted_twice` then `override_store_split` give 0.
The register reason is read from the allocation dump of the 105 source, not isolated by a test. One function.
