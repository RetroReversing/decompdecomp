---
title: agbcc dead first argument copy is a call through a register
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-29
---

A GBA game's command handlers begin `adds r3, r0, #0` (or `adds r4, r0, #0`) and seem never to use the copy. It is
not dead: the call at the end is `bl` to `_call_via_r3` (`_call_via_r4`), so the first parameter is a function pointer
and the call is `arg0(a, b)`. C that calls the veneer by its address name (`sub_080442FC(a, b)`) loses the copy and
stops at 110. No spelling of an unused parameter gave the instruction. Read a `bl` into a run of `bx rN` stubs as a
call through rN before anything else.

m2c's drafts already had the pointer call (315-665 by the app's judge). Two rewrites close them, now in decomp-repair
(#8345, `thumb_stream_word_read_before_cursor_store` and `thumb_void_tail_call_returned`):

- The target loads a stream word with `ldm r2!, {r0}` before storing the cursor back: read it, step the cursor in
  place, store it, then read the next word at offset 0. Where the word goes to a member, the destination pointer is a
  local loaded before the cursor (the two loads swap without it: 20).
- The epilogue `pop {r1}; bx r1` keeps r0, so the void draft returns the call's result.

Nine functions reach 0 under the profile above (seven from 465-475, two from 315 and 325). Seven more, which store the
word as a halfword, stop at 125-235: the target loads the destination pointer again for the call, which agbcc with
strict aliasing does not after a `strh`. All seven are 0 with `-fno-strict-aliasing` added, and three of the nine,
judged with it, stay 0. One of the seven also reaches 0 with that pointer read as `volatile` (scaffolding, not made a
rule). This points at this code being built without strict aliasing; no compiler setting was changed.

Failed before this: a separate next pointer (355), a `s32 *` dummy (355), a call through a cast address (410),
`old_agbcc` (125 and 235 on the two halfword ones tried, as `agbcc`).
