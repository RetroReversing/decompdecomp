---
title: A global refill stored twice by a no-op byte-order macro keeps its forced address in a register
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64 -mno-split-addresses -fforce-addr
evidence: verified
date: 2026-12-26
---

What the functions looked like and the exact compiler and flags:

Four functions of a Huffman audio-stream decoder linked among the SDK's code in an N64 game. The game's own code is
`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`; these need `-mno-split-addresses -fforce-addr` added
(sn281-library-code-no-split-addresses-force-addr has the tell). They are not SDK code, so the pair is not a sign of the SDK alone.

The source changes, and the measured results under the pair (the judge on this computer, then the app's; each row takes one
edit back from the matched C):

| Function | edit | before | after |
|---|---|---|---|
| bit reader, 117 instructions | each `G = *s->cursor++;` followed by `G = G;`, as `G = BIG16(G);` with `#define BIG16(x) (x)` leaves it | 300 (45 and 255 with one of the two) | 0 |
| tree decoder, 257 | the chosen child in its own `s16 next`, copied to `node` only when the walk goes on | 400 | 0 |
| tree decoder | `CopyRun(run = (Run *)((code & 0xFF) * sizeof(Run) + (s32)table->runs), &out[n])` for `CopyRun(&table->runs[code & 0xFF], &out[n])`, a static inline | 240 | 0 |
| header check, 47 | plain typed C with `/` on 64-bit values, once the pair was set | 510 saved under the plain flags | 0 |

The third edit has two parts: the assignment to a local inside the argument gives 5, and the integer sum with the scaled index
first gives the last `addu` operand order. Assigned in a statement before the call it scored 425.

Why (a hypothesis from the listings, not read in the compiler's source):

`-fforce-addr` puts `&G` in a register. With one store, combine folds that address into `sh $v0, %lo(G)($at)`. A second store
of the same halfword is one more use, so the address stays whole (`lui $v0; addiu $v0; sh $v1, 0($v0)`), and the dead second
store is dropped later. The extra use also raises the hoisted address's priority, which orders the caller-saved registers.

Failed experiments that would otherwise be repeated:

- The macro is not needed for the bytes: `G = G;` written plainly gives 0 as well. That it was a macro is a guess at the original.
- The table loader of the same file (99 instructions) stops at 20: in `for (i = 0; i < 16; i++) { prev = G[i]; s[i] += prev; G[i] = s[i]; }` the
  target has `&G[i]` in $a1 and `prev` in $a2, ours the other way round. About 60 spellings of the body, types of `prev` and `G`,
  loop forms and inline helpers all gave 20 or more.

What is controlled evidence and what is not:

The rows are controlled on one function each. The repairs are decomp-repair's `narrow_global_refill_stored_twice`,
`tree_step_fresh_child_local` and `call_argument_element_address_sum_local`.
