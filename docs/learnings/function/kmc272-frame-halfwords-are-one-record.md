---
title: Halfword locals stored to the frame and read back, no address taken: one record of three s16
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 102-instruction N64 leaf that turns a position into a grid cell. The target keeps three halfwords in its frame (`sh $v0, 0x0($sp)`, `lh
$v0, 0x4($sp)`, `sh $v0, 0x2($sp)`) though nothing takes their address. m2c names them `s16 sp0; u16 sp2; s16 sp4;`: as scalars they live in
registers and every frame access is lost (6840). A saved best had made them `volatile` (3650), which reloads after each store; the target
forwards the value it just stored.

They are one record, `struct { s16 x, y, z; } v;`: six bytes stay in the frame, and GCC still forwards a member just stored. Written plainly
(`v.x = pos.x; v.x -= origin.x; if (v.x <= 0) v.x = 1; v.x /= size; ...; v.y = v.x + v.z * width;`) it was exact at the first compile.

From m2c's draft (isolated judge) the record alone gives 255, and reading the stored middle member back instead of its temporary gives 0; the
draft's other temporaries can stay. From the `volatile` best the record gives 440, and `reused_temp_split` 0.

decomp-repair rule `m2c_frame_halfwords_one_record` does both edits in one child: 6840 -> 0. One function.
