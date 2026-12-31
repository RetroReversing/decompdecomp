---
title: IDO 5.3 WESS module loader and aligned marker view
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0
evidence: verified
date: 2026-12-31
---

A 380-instruction WESS module loader checks the audio system, opens a module, reads and validates its module and
patch headers, loads or decompresses the data, and lays out sequence, track, voice and callback work areas. Public
`wess_load_module` in Doom64-RE commit `205d765a8e1fa129899cc8be9558358f3a8c6c76`, `doom64/wessapi.c`, supplies the
operation and genuine record definitions. Native calls establish the file-read destination, size and handle roles,
and the decompression hook's type, source, offset, destination and size arguments. The target reads uncompressed
data before the compressed branch and obtains the workspace pointer after header validation. The public and native
versions must be reconciled rather than assumed identical.

A typed reconstruction using those source and native facts scored 564 with IDO 5.3
`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`. Reordering the used workspace and
read-length locals placed their homes at the native stack offsets, 564 → 550. Writing the compressed-path size as
the actual header member at the hook call, rather than sharing the read-length local across both branches, removed a
long optimizer register range and its subsequent register rotation, 550 → 15. These are measured controls on this
function and profile.

The last three rows exchanged the temporary registers for the module-ID word and its expected marker. A separate
verified loader had shown that its expected marker was an existing aligned byte-string symbol. The corresponding
symbol for this loader is also an existing aligned eight-byte `SN64` marker. Declaring that symbol as a byte array and
reading its first aligned word changed only that marker view and scored 15 → 0. The word view relies on this
compiler, ABI, alignment and aliasing behavior; it is not a portable general-purpose cast rule and does not create
new marker data.

A fresh app compiler trial and save reverified the exact source and profile; an independent check confirmed all 380
rows. The public source, native control flow, types and compiler profile changed together from the saved draft, so
its earlier score is not an isolated before-and-after rewrite. The local-order, compressed-size and marker controls
above are each observations on this single reconstructed function, not a claim about every WESS version.
