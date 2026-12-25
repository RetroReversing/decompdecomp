---
title: GCC 2.96, a two-page drawer loop: counted up, indexed member arrays, a work-RAM callee and a hoisted address (GBA)
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

An 88-instruction Thumb function of a GBA cartridge (`camelot-gcc -O2 -mthumb -mthumb-interwork`) that draws the same page twice. Each
turn reads two words from a record at one halfword index, makes nine calls, two of them to a routine in work RAM through
`_call_via_r7`. m2c gives `v = 1; do { i = M2C_FIELD(p, u16 *, N) * 4; a = *(s32 *)(p + (i + K1)); b = *(s32 *)(p + (i + K2)); ...; v -= 1;
f(a, b); g(); } while (v >= 0);`.

The source change, and the measured result before and after (scores, the judge used):

Isolated judge; the app records this function, and its copy at another address, matched. Typed source:

- `for (i = 1; i >= 0; i--)`, callees returning words: 130. The one whose unused result the target ignores (`ldr r0; ldr r1; adds r2`
  before the call) declared `void`: 60.
- `for (i = 0; i < 2; i++)`: 0. The loop pass reverses it and sets the counter after the hoisted addresses (`mov r8, r0; movs r6, #1`);
  the countdown, as `for` or `do`, sets it between them.

From a 64-instruction sibling's own m2c draft (1055): unused callees `void`, the work-RAM callee as an `extern s32` long call and the
pointer global as a symbol 420, the two reads as member arrays (`((struct { u8 pad[K]; s32 items[1]; } *) p)->items[p->cur]`) 20, counted up 0.
The same steps on the 88-instruction one's draft, rebuilt in m2c's style because the original was no longer saved: 1780, 80, 0.

decomp-repair rules, in this order: `discarded_result_void`, `thumb_work_ram_thunk_call_long_call`, `thumb_pointer_global_literal_as_symbol`,
`thumb_scaled_halfword_index_member_arrays`, `thumb_countdown_step_above_calls_count_up`, `thumb_long_call_callee_returns_word` (#5698, which also
extends the second and third).

Failed experiments that would otherwise be repeated:

- The pointer global by name in one place and `*(s32 *)0x0300XXXX` in another: the address is loaded twice, 2505 with everything else right.
- Counting up alone, the byte sums kept: 1700.
- The work-RAM callee itself declared `void`: 30 (`r0` loaded first for the call through r7). Its result is unused, but it returns a value.

What is controlled evidence and what is one function:

The loop's direction, each `void` and the callee's return type were each varied alone. The two functions share one code pattern in one game.
