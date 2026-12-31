---
title: IDO texture animation sequencing from public source
kind: function
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A 481-instruction animation sequencing function grouped texture names into two
arrays of ten pointers and linked each sequence. The native code used byte
loads for the name's frame character, `qMemset` for both arrays and `qStrcmp`
for the suffix. Its link loops were unrolled four ways. The public counterpart
was the sequencing part of `Mod_LoadTextures`, separated into its own function
in this build.

The first complete typed reconstruction, including the public loop structure,
record layout and genuine locals, scored 0 in the local judge with the compiler
and flags above. The app accepted the same source and profile as a match. Its
source SHA-256 was `ca3d5abafd877af0c08001fee4f22e809481c04a8e460c1ebf1d7c9b583fd592`.
The stored machine draft scored 46483 under its original profile and 13036 in
a recorded probe under the profile above. This is a combined source and
profile change, not an isolated compiler experiment.

The matched memory helper takes `(void *, s32, s32)` and returns void; the
string helper takes two unsigned byte pointers and returns `s32`. A `lbu`
shows that the input byte is unsigned, but does not prove that the receiving
local is an unsigned byte: the public local is `int`. The native function has
no public-source error calls for invalid names or missing frames, and directly
uses the frame pointers. Preserve the target's behavior when adapting a public
counterpart.

This is one verified match, not a controlled demonstration that any one type,
loop spelling or declaration caused the result. Reconstructing the full
control flow and record relationships is not a safe local JSON rewrite based
on this observation alone.
