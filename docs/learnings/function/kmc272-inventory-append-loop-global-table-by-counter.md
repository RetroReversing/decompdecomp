---
title: An inventory list builder: elements by counter, not a stepped global or byte offset; one object local per loop (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 239-instruction N64 function: count the flagged entries, allocate 12-byte records, append one a flagged entry (spawning an
object and setting its rates by `0x6E000 / speed`), find the selected one, place the objects. Its saved best stood at 780.

Written from the target with typed records and four plain `for` loops (`list[n].index = i;`, `n++` in the arm) it was 140 at the
first compile, register rows only: the object's pointer and the element's address exchanged between `$a0` and `$a1` in the append
loop. One `obj` local served the append loop and the last loop; a local for each loop was 0. Respelling the append loop's
assignments, or its tests through the element, changed nothing (140); an element pointer local beside the split was 5.
The 0x20 unused frame bytes are the four loops', not a buffer (the best had `volatile u64 scratch[4]` for them).

From the saved best (the app's judge):

- Its last loop stepped the global table pointer itself (`list += 0xC;`), so the table was lost afterwards: elements read by the
  counter 220, with the counter stepped last 60 (`global_table_stepped_by_loop_as_element`).
- The append loop's byte offset as a count of records, `n * 0xC`: 0 (`byte_offset_append_counter_scaled`; 720 alone). The sign is
  the register's zero after the constants hoisted out of the loop, where a written offset's zero comes before them.

None of 3,439 other library children improved the 60. decomp-repair #6603.
