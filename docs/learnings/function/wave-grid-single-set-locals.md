---
title: Wave grid: a sum placed just before the next call is a local set exactly once
kind: function
compiler: sn-n64-272-0001-as0004 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
families: one_web_split, member_call_result_in_halved_local
date: 2026-12-30
---

What the function (or case) looked like and the exact compiler and flags: a 376-instruction vertex grid whose loop body
makes seven calls to a cosine helper, SN GCC 2.7.2 (above). The draft had 306 left: the phase sum
(`sll $s2, $s2, 3` .. `addu $s2, $s2, $v1`) stood on the wrong side of the third call, and spill slots and operand order
differed.

The source change, and the measured result before and after (scores, the judge used): the standalone judge for every
step, then the app recorded 0.

- `z / 2000` written in place instead of kept in a local, and `[count + base]` instead of `[base + count]`: every stack
  row gone. Spill slots follow the order in which the values are born.
- The phase in a local of its own, `angle = a * 8 + b * 20;`, instead of accumulated in `a` (`a = a * 8 + b * 20;`):
  1370 -> 0 with the rest in place. The `-dS` trace shows why: the first scheduler works backwards, and the sum has
  priority 5 against 7 for the next call's argument (a load is on that path), so it is taken last and lands above the
  argument's code. An instruction that sets a register set exactly once in the function is launched as soon as it is
  ready (`7f000001` in the ready list), so it lands right before the call, as in the target.
- The used-up `a` holds the 0xFF colour: that keeps the colour in the saved register the target uses.
- The height local also holds an early call's result (`y = pack(..); o->state = y;`) and is stepped, `y = sum; y /= 2;
  y -= 400;`: 10 -> 0. Set in two blocks, it is no longer tied to the sum's register, so the sign bit is added in `$v0`.

Failed experiments that would otherwise be repeated:

- `ang = ang * 8; c = f(..); ang += b * 20;` round the third call: 195 at best, the products stay behind the call.
- The next call's argument in a local, before or after the sum: 680 at best, the same code as without it.
- Letting the phase local hold an early call's result: 0 becomes 35, since it is then set twice.

What is controlled evidence and what is one function: the scores and the scheduler trace are from this one function. The
early call result was also needed in a sibling grid (`guard_call_result_in_later_local`).
