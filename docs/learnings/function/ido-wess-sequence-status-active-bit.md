---
title: IDO -O2 WESS sequence status and the active bit
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A 59-instruction N64 sequence-status routine validates an integer sequence number, locks, scans 24-byte sequence
records, and returns the state of the last matching active sequence. The public WESS `wess_seq_status` supplies the
loop and status meanings. The native validator takes an `int` and returns an `int`; it checks the argument's range
and whether its record is present. The native scan loads the sequence number with signed `lh`, while the public
header declares that field unsigned. The reconstruction follows the native signed load; it does not establish the
original header's declaration.

The native active test uses a full-word `lw` and `srl 31`. On the big-endian target, that selects bit `0x80` of the
first flag byte. The public flag definitions identify that bit as active and identify stop, restart, pause and handle
among the other seven bits. The candidate groups those seven bits without assigning invented roles to the remaining
bits and does not read or modify them. The compiler's bitfield layout and full-word access are target-specific, not a
portable C guarantee.

With the native record layout, validator signature and source-backed loop in place, expressing the active predicate
as a flag-byte mask scored 400 under the full profile above: its only two differing instructions were the byte load
and mask in place of `lw` and `srl`. Representing the high bit as a one-bit field with the other seven grouped scored
0 in the local judge and the app's fresh trial. The app saved the result, and an independent check confirmed score 0
and all 59 instruction rows equal. This is one verified match, not evidence that the original source used bitfields.
The saved source SHA-256 is `cd37a585762c3f32a74387fce208311508290fc8792a95d79981a498fddf4d82`.
