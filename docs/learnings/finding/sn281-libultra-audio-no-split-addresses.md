---
title: SN GCC 2.8.1 libultra audio code is built without split addresses
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mno-split-addresses -mfp32 -mgp32
evidence: observation
date: 2026-12-29
---

Three functions of one N64 game (South Park: Chef's Luv Shack), all from their saved bests to 0 in one session.

- The libultra envelope mixer (`alEnvmixerPull`, 339 instructions) and the compact sequence player's voice handler
  (`__CSPVoiceHandler`, 332) have jump tables loaded as `lui $at; addu $at, $at, $v0; lw $v0, %lo(table)($at)`.
  The project's default profile gives `lui $t0; addiu; addu; lw 0($v0)`: the target wants `-mno-split-addresses`
  (`-G0 -mips3 -O2 -mno-split-addresses -mfp32 -mgp32`). The sequence handler went 3800 (saved, KMC profile) to 1675
  by the profile alone.
- Under that flag a table the target keeps in a saved register (`lui $s5; addiu $s5, %lo(D)` before the loop) is not
  lifted out of the loop from `D[i]` subscripts (one `symbol + register` access each, 4740). Written `*(D + (i))` it
  is (0). Library rule: `hoisted_symbol_subscript_as_pointer_sum`.
- A float converted into a `u8` member whose address the target forms before the unsigned-conversion compare is
  `{ u8 *at = &p->f; *at = (u8)x; }` (310 -> 0). Library rule: `float_to_byte_member_address_first`.
- Envelope mixer, controlled on that one function: the filter parameter copied into a typed local after the
  declarations gives the target's prologue order, and the volume squared through a temporary (`v = c->value;
  v = (v * v) >> 15; e->volume = v;`) keeps the control pointer's register over the halfword store (1090 -> 515).
- A third function of the same stretch (a 228-instruction bit unpacker, saved 25286) was `-O0` (`$fp` frame): exact
  from plain C with `i = 0; while (i < n)`; the `for` spelling left one `nop` (100), which the existing rule
  `counted_for_to_while` rewrites.

`gcc-2.8.1-pm-sn-as` gave identical scores with and without the flag, and was not exact on the two -O2 functions
(4740 and 3075 where `sn-n64-281` without split addresses gave 0 and 1675 on the same source).
