---
title: Typed rewrites of a resource activator, a text drawer and a Huffman decoder (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281)
evidence: verified
date: 2026-12-29
---

Three N64 functions of one game whose m2c drafts sat at 12798 to 40195, written fresh from the target with the matched
siblings' records and `static inline` helpers. All judged 0 by the running app, per-function profiles.

**Resource activator, 591 instructions** (`-G0 -mips3 -O2 -mfp32`): 3465 at the first compile, then 1430, 1135, 0.
- A global's address and value loaded again (`lui; lw`) right after `sw $v0, 0x530($v1)` though nothing invalidates it:
  the store ends *both* arms of the `if`/`else` before it, and jump2 merged the copies. The join label ended cse's
  block. Spelling the store through a pointer, a one-shot loop or an inline setter changed nothing (GCC 2.8.1's
  `note_mem_written` never invalidates a scalar for a store at `reg + offset`). Family `join_store_into_leaves`.
- Two saved registers exchanged round an inlined "send message" helper: the helper had the same
  `if (cmd == 0xE08) { flags = ..; data = ..; }` block as its matched sibling. No call passes 0xE08 and the block folds away,
  but it makes the parameters written ones (1135 with a local copy instead, 1325 with neither, 0 with it).
- `f64` constant 1000.0: read at its pool address (`*(f64 *) 0x20A9D0`), since the literal had no address to link to.

**Text drawer, 525 instructions** (`-G0 -mips3 -O2 -mfp32`; `-mfp64` is 175 worse): 2301, 620, 320, 0.
- `y = a; y -= b * s;` rather than one expression keeps the value in its saved float register.
- `x1 + 1 - width` folds to `x1 - (width - 1)`; a local for `x1 + 1` keeps the order.
- An inlined helper compared a local box with a global's members: passing `&G` keeps the address in a saved register
  across the helper's call (320), naming `G.x0` in the helper gives 0. Setting the parameter after the call is still 320.

**Huffman decoder, 366 instructions** (`-G0 -mips3 -O0 -mfp64`; `move $fp, $sp` names the level): 750, 310, 100, 0.
- `j EPILOGUE; nop; j END; nop` at the end of the last `else if` arm: an empty `else { }` follows it (decomp-repair rule
  `unoptimized_returning_else_if_empty_else`).
- An extra `nop` between two loops: the second is in a block of its own (`unoptimized_loop_after_loop_braced`).

Controlled: the empty `else`, the braces, the store in both arms and the helper's block were each undone alone, with the
scores above. The rest is one function's evidence.
