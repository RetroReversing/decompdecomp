---
title: IDO counted glyph loop initialization controls address scheduling
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

Quake's 71-instruction Controller Pak save-screen renderer at `0x80035fe0` draws a title, frame, 16 glyphs,
two labels and a cursor. A typed candidate scored 80 under `ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm
-Wab,-r4300_mul -woff 649,838,712`: only loop setup differed, with the lookup-table and glyph-buffer address
low halves materialized in the opposite order and the loop index initialized too early.

Rewriting the same 16-iteration traversal as a counted `for` loop, with the three real loop steps in its increment
expression, reduced the score **80 to 20**. Moving the used glyph-pointer initialization alongside the index
initialization into that loop's initializer reduced **20 to 0**. Both versions retain the target's draw order,
coordinates, pointer steps, and byte lookup; no unused variable or padding was added. A guarded diagnostic capture
of the 80-point source showed ugen introducing the glyph address before its implicit lookup-table address, and
all instrumented function fingerprints agreed with the normal compile. The capture identifies an ordering
observation, not the compiler's internal reason for the successful loop form.

The native code passes four arguments to the image and tile drawing interfaces and three to the frame and text
interfaces; it ignores their return values. The exact candidate references the existing native label addresses
`0x800749a0` and `0x800749b8` as external byte arrays, so it supplies no replacement string data. The renderer
reads 16 bytes at `0x80086e80`, zero-extends each byte, and uses it as an index into the existing lookup table at
`0x8006ca40`. The table declaration has unspecified extent and preserves the native access; it does not assert a
256-byte object. The symbol catalog places the next table symbol 32 bytes later and the next buffer symbol 16
bytes later. The normal setup calls a producer whose output is 16 five-bit values, in the range 0–31. Other paths
can write or copy into the buffer, so neither arbitrary state nor corrupt saved data has a proven universal range.

The exact app trial and suggestion saved the match. An independent read-only check confirmed all 71 instruction
rows and both saved source hashes equal to
`e933fec65f0c39a86cb1049117d08922af2e06ef0761178222d9c9d9df789912`. This is a controlled source-form result on
one function, not a general guarantee that moving initializers changes scheduling in the same way elsewhere.
The source and game data remain private.
