---
title: IDO 5.3 WESS stop-by-type track dispatch
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0
evidence: verified
date: 2026-12-31
---

A 128-instruction WESS routine stops tracks for active sequences of a specified type. Public
`queue_wess_seq_stoptype` in Doom64-RE commit `205d765a8e1fa129899cc8be9558358f3a8c6c76`,
`doom64/wessapit.c`, identifies the three arguments, the copied type, mute-release and duration locals, and the track
dispatch. Native code checks the module, locks, scans 24-byte sequence records and dispatches through a driver table
for each valid track index. It decrements the remaining sequence count for every active sequence, including those
whose type does not match; the track count decreases only after a non-sentinel index is dispatched.

The public source restores the prior mute-release value after the active-count guard. This target restores it inside
that guard: when the initial active count is zero, it neither sets nor restores the value. The reconstructed source
follows the target. The callback takes a pointer to an 80-byte track record, selected through the track's patch type;
the native index is an unsigned byte and `0xFF` is the sentinel. The public driver declaration is a table of
pointers to function-pointer tables. That is a supported view of the observed call, not proof of the original
header's exact declaration. The public sequence number field is unsigned 16-bit even though this routine compares
the separate 32-bit sequence type.

A reconstruction using the public source's real parameter copies and locals, full track fields, native flag view,
count behavior and restore placement scored 0 under IDO 5.3
`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`. A fresh app trial and save reverified
it, and an independent saved-state check confirmed all 128 rows. The saved draft scored 5366 under its former
profile; source, types and profile changed together, so that difference does not isolate a compiler rule. This is one
verified function and does not establish the declarations or behavior of every WESS version.
