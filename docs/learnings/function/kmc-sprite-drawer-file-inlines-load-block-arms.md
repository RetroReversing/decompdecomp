---
title: Two sprite drawers exact at the second compile: the file's matched getters as static inline, a whole gDPLoadTextureBlock in each format arm (KMC GCC 2.7.2 -O2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

An N64 sprite drawer (743 instructions, saved best m2c's untouched draft, 49500) and its scaled, mirrored twin after it
(1144 instructions, draft 64319). Both were written once from the target, the function's own profile unchanged. App's judge:
first 132 -> 0, twin 300 -> 0, one more compile each.

What decided it:

- **Read the matched neighbours of the same file first.** Six near-identical blocks with four calls each (stamp a table entry
  with the time, load it when empty) are the file's own small function, already matched; its flag getter,
  position getter, palette and image lookups (`T **out`) and size summer stand in the drawers as `static inline` too. Each
  output pointer explains a frame word (`0x10`/`0x12`, `0x14`, `0x18`): those locals are in memory because their address is
  passed to an inline.
- The getter ends `Rec *r = &T[id]; return r->h->flags;` as in its own match: that gives `addu $v0, table, offset`, while
  `T[id].time = ..` gives `addu $v1, offset, table`.
- **Which helpers are called and which are inlined follows the file's order:** the twin calls the image lookup with a `jal` inside
  the inlined size summer (defined before the lookup) and has it inlined in its own loop.
- **m2c's two loop cursors (`s0 = s1 - 4`, stores at -4 and 0, `s1 += 0x18`) are loop.c's reductions of one `gfx++`.** Each format
  arm of the `if`/`else if` chain holds the whole seven-packet `gDPLoadTextureBlock`; cross-jumping makes the shared tails.
  `bgez; addiu 3; sra 2` is `w * 2 / 8` (16 bit), a bare `srl 3` and `srl 1` are `w * 1 / 8` and `w * 4 / 8`, all on a `u16` width.
- The twin's tile word, `-(t != 0) & 0x7040000 | 0x7000000`, is `gDPSetTile`'s with `t ? 1 : 0` for the mirror flags and
  `h == 32 ? 5 : 6` for the masks. `u16 x = px + img->x * sx;` gives the `c.le.s` against 2^31 ladder by itself.

The last edits, each measured alone on the finished source:

- A lookup helper's index parameter `s32` as its own match has it: 125; `u16`: 0. Alone the two compile the same; inlined in a
  loop over a `u16` counter the word form masks the counter first.
- `u16 x, y` declared after the count: 7 (spill slots); before: 0. The library's `late_declaration_nest` finds it.
- The lookup's prototype with an `s32` index in the twin: 300 (`sll; sra` for the target's `andi`); `u16`: 0.

Library: decomp-repair #7407 (`m2c_load_block_dxt_unsigned_ladder_expression`, 4165 -> 0 with the ladders written out in the finished
source; `m2c_table_entry_touch_load_static_inline`, 7160 -> 605, then `typed_record_loops` 0;
`inline_helper_word_parameter_copied_narrow`, 125 -> 0; `callee_u16_param_andi_narrow`, 300 -> 0). The first two fire on both
drafts. The ladder rule lowers both (49500 -> 44680, 64319 -> 57114); the helper rule lowers the first (46375) and raises the twin
(90124), so a greedy chain won't take it there. What still needs a module is folding the two cursors and shared tails back
into packets (requests 1798320152-f775 and 1798320152-d27d).

Two functions of one file; the single-edit scores are controlled, the claim about definition order is only consistent with them.
