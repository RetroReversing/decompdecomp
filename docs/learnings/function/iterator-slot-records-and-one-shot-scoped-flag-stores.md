---
title: A list helper's iterator copies are two-word frame records, and two flag stores need a one-shot scope (644 -> 0)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

SN GCC 2.8.1 (`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`), a 105-instruction N64 function that unlinks a
node, links its item into a global list, resets some flags and redraws.

- The target's frame is 0x50 with a pointer stored into frame slots 8 bytes apart (and copied between them), most never
  read. Declare them as two-word records (`typedef struct { void *p; s32 pad; } Slot;`), as five locals or `Slot
  slots[5]`: `slots[1] = slots[4] = slots[3] = item;` before the call, `slots[2] = slots[3]; slots[0] = slots[1];`
  after it. A matched neighbour that calls the same helper showed the shape; m2c keeps them as `void *spNN` and drops
  the lowest copy. Library rule: `m2c_iterator_slot_records` (the machine draft 2636 -> 1770).
- The list head's address is the global plus 8 through a `static __inline__` helper, so it is not folded.
- Two symbols 0x20 apart reached off one register are one record.
- With the typed rewrite at 1040, `do { X = 1; } while (0);` around the first flag store gave 630, around the last one
  415, around both 0. The scope keeps the store ahead of the following load and out of the next call's delay slot.
  `prove_chain` reaches 0 from the 1040 source with `run_weight_scope` then `statement_scope_weight`. A `volatile`
  declaration (755 to 845) and inline setters (1040) did not.
