---
title: A text drawer's adjacent table symbols read as one record array (KMC GCC 2.7.2 -g)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

An N64 text drawer of 238 instructions: a glyph loop over a string, with a font table indexed by a mode byte plus an
offset looked up in a {f32 key; s32 value} list. The function's profile lacked `-g`, which its neighbours use.

Exact with the judge from a typed rewrite, and from the saved best (5615 under `-g`) by these edits in order:
dropping two float arguments invented before a call (5445), indexing the string with its own counter instead of a
pointer with a signed end bound (4325), an indexed `for` over the key/value list through the global the pointer was
stored to (2475), a call in each arm instead of a default overwritten under a negated guard (500), and the three
reads at one shared byte offset over adjacent symbols as members of one record array, the image pointer chain in one
expression (0).

Failed: the image chain as one expression, or moved after the two global stores, while the three reads stayed casts
on separate symbols (180, 680, 935).

One function; the call-per-arm step is decomp-repair rule `defaulted_argument_call_arms`, the rest is on the repair
list.
