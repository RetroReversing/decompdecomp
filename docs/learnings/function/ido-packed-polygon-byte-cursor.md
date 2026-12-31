---
title: IDO -O2 packed polygon sizing and a byte cursor
kind: function
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A 60-instruction N64 renderer function sizes a polygon buffer, allocates it, then assigns each surface a slice and
builds its polygon. The native builder writes a short edge count followed by five shorts per edge. Its caller advances
through surface records of 0x30 bytes and reloads the model's count in the second loop. The public Quake
`BuildSurfaceDisplayList` has a related role, but uses a different polygon format; it does not establish the original
N64 source. The allocator's matched signature returns a pointer and takes a size and a name.

The saved draft scored 1110 under its saved MIPS II profile. Earlier diagnostics reported 110 under the full MIPS I
profile above and 65 after merging loop temporaries. A native-adapted version using the short-sized count and vertex
fields, with a byte offset for the second cursor, scored 5 under that MIPS I profile. Its sole remaining instruction
was `addu` with the two source registers reversed. Writing the running cursor as an `unsigned char *`, storing it as a
`short *`, and advancing it with a compound byte increment produced score 0 in the local judge and an exact app trial.
The app then saved the exact source and profile. The code's shape is a reconstruction, not a claim to have recovered
the original C.

The first native-adapted short-pointer cursor scored 480: the second loop multiplied by ten directly instead of the
target's multiply by five and shift. Reversing the operands of pointer addition in the score-5 candidate still scored 5.
The score-5 to score-0 comparison changes the cursor type, store cast and update expression together; it does not
isolate which change caused the register ordering. These are observations from one function, not a general compiler
rule or a controlled repair test.

The saved source SHA-256 is `33fe4931ce08ae7b6288cac938502ff64bbf270a924a68f332b32363fd5f29a9`.
Independent compilation used the actual context header SHA-256
`0b6af21b846a713f276f53a802682475e3e3c119fafce9f29b6ce40901224b43` and produced object SHA-256
`8b2bb40bff594289bf28647af069f653945e99db714964667c0bf9c6fe63f15b`. The linked and ROM target bytes were identical
for all 240 bytes (both SHA-256 `089fada4e7b59a8e9267d512295eb48f1e7bc0391ebe594f446dbb5e9f2c606a`), with
`exact` and `instructions_exact` true and no linker problems, data mismatches or missing reads. The required nine-byte
ROM read at `0x800735e0` matched the emitted `polygons` string including its terminator (SHA-256
`f0e8489962b904d9e52eabec2fbe3fefd637f7d4116ceb6f9b97994354580316`). The object also contained `.reginfo`
metadata. The saved app result was independently checked as matched at score 0 with all 60 instruction rows equal.
