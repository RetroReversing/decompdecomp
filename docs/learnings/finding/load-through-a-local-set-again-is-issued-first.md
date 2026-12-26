---
title: A load through a local that is set again later is issued first; a once-set local's load waits (SN GCC 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 640-instruction N64 function that starts an explosion of a model (SN GCC 2.8.1, flags above). It reads three buffer
pointers from one global record, tests all three and copies triangles in a later loop. The target issues the triangle
pointer's load before the other two; the natural C issued it last.

The source change, and the measured result before and after (scores, the judge used):

`outTris = G.tris; outVert = G.verts; outMesh = G.meshes;` became `dst = G.tris; ...; outTris = dst;`, with
`dst != NULL` in the test. `dst` is the cursor the copy loop sets again (`dst = &outTris[mesh->first];`).
Isolated byte judge: 190 -> 0. The app recorded the match.

Why: sched1 treats a pseudo with exactly one set as "birthing" and launches its insn as late as it can
(`LAUNCH_PRIORITY`, 0x7f000001). A pseudo with several sets is not treated so and keeps its ordinary priority. So when
only the place of one load differs, look for a local of that type which is set again later in the function.

Failed experiments that would otherwise be repeated:

Reordering the three assignments did not move the load.

What is controlled evidence and what is one function:

One function; the effect was measured by undoing only this edit in the exact source. The scheduler's rule was read from
the pass dumps of this function. The step is on the repair list (1798261932-2f61).
