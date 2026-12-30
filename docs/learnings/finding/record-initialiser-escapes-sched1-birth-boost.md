---
title: A one-member record's initialiser counts as a second set, so a call's result is copied before the loop counter
kind: finding
compiler: SN GCC 2.7.2 (sn-n64-272-0001-as0004) -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-30
---

What the function (or case) looked like and the exact compiler and flags:

Two near-twin 59-instruction N64 list loaders: read a file, `n = size / 16`, `base = f(arg0, n)`, loop `n` times with
`base + i`, return `base`. The target has `addu $s3,$v0,$zero; blez $s2; addu $s0,$zero,$zero`; every plain spelling zeroes
the counter first and copies the result in the delay slot (10, two rows).

`birthing_insn_p` in the first scheduler holds a set-once variable's set back to the branch
(multiset-local-escapes-sched1-birth-boost.md). Here nothing could share the result's register: any other real value in it
would show as an instruction in `$s3`.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, then recorded by the app for both functions:
- the result in an initialised record, `struct { s32 slot; } first = { f(arg0, n) };`: 10 -> 35. The `.sched` dump shows a
  `clobber` of the record's register before the call; it counts as a set and emits nothing. The order is right, but the extra
  reference puts the result ahead of `n` in global allocation (0.455 against 0.417), so `$s2` and `$s3` change places;
- `n` first holding the address the read returned (`n = g(name, &size); p = n; n = size / 16;`) as well: 0. Combine folds that
  copy away and takes its set off the count, but the references stay, so `n` is allocated first again and is still set once.

decomp-repair rule `call_result_record_initialiser_before_counter` makes both edits as one child.

Failed experiments that would otherwise be repeated:

- An earlier value held in the result's variable (either parameter, the read's result, the count): 40 to 345. Combine folds
  a plain copy and takes its set off again, so the result is back to one set.
- Inline helpers, `while`, `do`, `goto` and early-return loops, the counter set earlier, indexed list entries: 10 or worse.
- Exact, but filler and not submitted: `do { } while (0)` between the call and the loop, and `base += n; return base - n;`.

What is controlled evidence and what is one function:

Two functions with the same C. The dumps are from this compiler; its source is not public, so the rule names come from GCC
2.7.2's `sched.c`. What the original wrote is unknown.
