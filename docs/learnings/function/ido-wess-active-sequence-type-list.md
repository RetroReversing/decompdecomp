---
title: IDO WESS active-sequence type listing follows its number-list sibling
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

Quake's `0x8004f4cc` gathers distinct active sequence types into an integer list. Its saved source scored 740
under the original profile. A reconstruction adapted from its independently matched number-list sibling reached
score 0 on its first local compile, then a fresh app compiler trial and ordinary suggestion saved the exact match.
The complete profile was `ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`.

The corresponding public reconstruction is `wess_copy_all_seq_type_active` in
[DOOM64-RE's WESS source at commit 205d765a8e1fa129899cc8be9558358f3a8c6c76](https://github.com/Erick194/DOOM64-RE/blob/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64/wessapit.c).
The native function checks readiness, enters the same lock, scans records and stops after the active count;
for each active record it searches the output list and appends the field only if absent. Its word loads at offset 8
read `seq_type`, not the signed sequence number at offset 2 used by the sibling. Its record stride is 24 bytes,
the active flag is the top bit of the first word, and the master structure's active count and record-table pointer
are at offsets 4 and 24. The public source identifies the algorithm; it does not prove the original native C types.

The working reconstruction retained the real iterator, count and list-pointer local roles of the public routine,
the native-width scan limit, and the sibling's layout-backed active-bit view. It used an indexed list assignment
for the target's address operand order. See [the number-list finding](ido-wess-active-sequence-list-native-layout.md)
for the prior measured controls and why fake stack padding was unnecessary. This sibling's first local candidate was
exact, so no separate controls here establish which source choices were independently necessary. No new global,
argument, padding or candidate-owned data was introduced. Full source and game bytes remain private.

An independent read-only saved-state check confirmed matched score 0, equality of all 59 instruction rows,
and identical saved best and matched source SHA-256
`9e2ed6e53bfa5117d00b0a2bb40c5bf34b0ddb6d5d495c559e379c9515cefedf`.
