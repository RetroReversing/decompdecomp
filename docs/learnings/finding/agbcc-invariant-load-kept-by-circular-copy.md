---
title: agbcc: copy a loop limit both ways to keep its indexed load inside the loop
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 130-instruction GBA decoder whose first loop is `buf[i] = data[i] ^ data[n]` with `n` the loop limit. The target
hoists only the array's address and computes `adds r0, r3, r2; ldrb r0, [r0]` for `data[n]` in every pass. In a do-while
loop `loop.c` sees that `n` never changes and hoists the address or the load as well; as a `goto` loop nothing is
hoisted (190); a volatile read keeps the load but not the address (175).

The source change, exact in the app:

    n = total - 1;
    if (n > i) do {
        do { k = n; } while (0);
        x = data[i] ^ data[k]; buf[i] = x;
        do { n = k; } while (0);
    } while (++i < n);

`n` and `k` are each set in the loop, so `loop.c` calls neither invariant. The two copies then share a register and
disappear. `k` set before the loop, with both copies at the end of the body, scores 375. A single-statement body
without `x` scores 495.

What is controlled evidence and what is one function:

One exact function. That `n = k` stands for something the original wrote is not claimed.
