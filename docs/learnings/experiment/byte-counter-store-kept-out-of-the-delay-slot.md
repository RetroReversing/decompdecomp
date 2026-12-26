---
title: A byte counter's `sb` left above a `j` with a free delay slot: only volatile gave it
kind: experiment
compiler: SN64 GCC 2.8.1 -G0 -mips3 -O2 -mfp64
evidence: observation
date: 2026-12-26
---

What the function looked like and the exact compiler and flags:
A 169-instruction N64 sound update (`sn-n64-281`, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`). A slot is freed with
`lbu; sw $zero; addiu; sb; j end; addiu $s4, $s4, 1`: the store of the global byte counter stays above the jump, and the delay slot takes the loop's step
from the jump's target. Another routine, which queues messages to this one, decrements the same counter.

Measured (isolated byte judge): the typed rewrite with the counter as `extern volatile s8` is exact, 0. Without volatile it is 1050: reorg puts
the `sb` in the delay slot.

Tried without volatile, no gain: `s8` or `u8`, `counter = counter + 1`, an array element or a record member (1110), a
raw address (1190), the free as a static inline function with and without a result, with the two stores swapped, `continue` for `break` in every
combination of the three copies (all 1050), one shared copy reached by goto (1715), an early `break` in the last case.

Open: the function was left unmatched, because the project allows volatile on hardware registers only and this is an ordinary global. The
evidence (reorg refuses a volatile memory reference for a delay slot, and the counter is shared with the routine that queues the messages, probably from another thread) points to a volatile declaration in the original.

Added later the same day, why no plain spelling can do it. The dumps of the plain and the volatile compile have the same insns up to and including
`.jump2`, except the `/v` flag on the counter's load and store: the `sb` is the insn directly above the `j`, with no label between. reorg's backward scan
(`fill_simple_delay_slots`, read in the public 2.8.1 source) takes that insn unless it is volatile, an `asm`, longer than one instruction, or below a
label. The hoisted `lui` in the target rules out a longer store, and jump2 threads away a label in front of a plain `j`. More spellings, no gain: a
`do { } while (0)` round the increment 1150, the increment through a pointer 1050, `u8` 1050.

A second witness is the routine that queues the messages, already matched. It reads the counter as `lbu; sll 24; blez`. A plain `s8` tested `<= 0`, an
`s8` element or an `(s8)` cast of a `u8` gives `lb; blez` (360): combine folds the extension into the load, which it will not do to a volatile one.
`volatile s8` with a plain `<= 0` is 0; the matched source had needed `(counter << 0x18) <= 0` on a `u8`. So look for that shift in a global's other
readers before spending time on the delay slot.
