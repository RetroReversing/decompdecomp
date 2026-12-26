---
title: A display-list cursor whose address is passed on: struct packets, tails in their arms, a buffer pick off a head local (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 307-instruction N64 object drawer, saved best 10805 (m2c's draft). The cursor is a local set from `*arg0`; its address goes to two calls,
so every step is a store to its frame slot (`addiu $v1, $v0, 0x10; sw $v1, 0x10($sp)`), and GCC joined the last packets of several arms.
Written as one block a packet on that local, 1329 at the first compile, 0 with the last item below.

- Each packet is written through a two-word struct (`p->w0 = A; p->w1 = B;`). Through an `s32 *` GCC reloads the cursor's slot after each
  store. Values read for a packet are record members for the same reason: the draft's cast reads alone cost the last 1635 -> 0
  (`field_macro_member_access`).
- Packets both arms of an `if` end with are written once after it; left in both arms GCC did not merge them (6715 against 2330).
- `addiu $s1, $s0, 0xC8` in the delay slot of the first test, then twice `move $a0, $s1` / `addiu $a0, $s0, 0x648` after `beqz`: the first
  buffer's address is a local set once (`first = o->buf[0]; .. o->cur ? o->buf[1] : first`). `o->cur ? o->buf[1] : o->buf[0]` in both places
  turns the test round and loses the saved register (1329); an inline getter that starts from the member scores 894.

The library stops at 7470 from the draft. The structural step (packets and tails, one child, 1635) is on the repair list (1798263931-50c8);
nothing here needs another profile.
