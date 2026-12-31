---
title: Original GL node loader with authenticated native records
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A 135-instruction BSP node loader matched on the first local compile after using
id Software's original GL `Mod_LoadNodes` body with the native resource-reading
interface and independently checked record layouts. The standalone exact judge
returned byte-identical under the full profile above. A recorded compiler trial
and ordinary save then returned MATCH; a fresh saved diff confirmed all 135 rows
equal. This is one verified function, with no isolated compiler-rule claim.

The original body declares ordinary integer loop, count and index locals. It
assigns the endian-converted plane number to a real index local before adding it
to the model's plane array, then reuses that local for signed child indices. It
retains the nested counted loops and the original node-versus-leaf child meaning.
The native acquisition path reads a WAD catalog entry into temporary storage,
then allocates the converted node array. No extra argument, forced register,
opaque record filler or unused local was introduced.

The native model is 0x170 bytes: its name is 16 bytes, it lacks the desktop flags
member, and it retains the GL clipbox and separate clip bounds. Its cache is at
0x16c. Runtime nodes are 52 bytes with six floating bounding values, a parent,
a plane pointer, two child pointers and two 16-bit surface fields. Runtime leaves
are also 52 bytes, sharing the contents, visibility frame, floating bounds and
parent prefix, followed by compressed visibility, entity fragments, the first
marksurface pointer and marksurface count. The desktop leaf's key and ambient
sound tail is absent. Adjacent native loaders independently establish these
sizes and fields; a software-renderer short-bounds layout or an unchanged desktop
leaf gives incorrect pointer arithmetic.

Disk nodes are 24 bytes with a 32-bit plane index, signed 16-bit child indices,
signed 16-bit bounds and two 16-bit surface fields. A negative child selects a
leaf; a nonnegative child selects a node. The catalog has the published 32-byte
WAD record roles: file position, compressed and expanded sizes, type, compression,
reserved bytes and name. The native resource reader actually consumes these
fields. The candidate's unsigned expanded-length view describes valid,
nonnegative resource lengths. Unsigned division by `sizeof` does not prove the
original catalog field's signedness; the public header declares it as `int`.

Native call sites and callees establish pointer-returning temporary and named
allocators, the three-argument resource reader, signed 16-bit and signed 32-bit
endian helpers, and the two-argument recursive parent setter. An older saved
temporary-allocator draft declared a void return even though the native caller
uses the returned pointer. Correct helper contracts were checked before compiling.
Valid input requires allocation-fitting lengths, complete disk records and valid
plane, node and leaf indices.

Historical notes reported a 45-point typed candidate that already used floating
bounds and 52-byte nodes but embedded the endian call inside its plane expression.
It was not recompiled as a controlled baseline here. The authenticated full
records, original declaration roles and body, and real helper interfaces were
installed together, so neither a controlled 45-to-0 comparison nor causality from
one local or expression is claimed. Private source, hashes, native listings and
judge receipts remain outside the repository; this note contains no game source
or ROM bytes.
