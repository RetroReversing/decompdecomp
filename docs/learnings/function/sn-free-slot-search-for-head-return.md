---
title: free-slot search as a for loop with its exit return in the body (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 -O2
evidence: verified
date: 2026-12-24
---

A 79-instruction N64 free-slot search: a ring of 16 slots from a saved start index, two `continue` skips, a `break`
on the slot taken, then a call that claims it. Exact under `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp64`; the recorded KMC profile gives 1064 on the same source. The sign of the profile: `lui %hi`
of both globals hoisted into saved registers and `bnel`/`beql` back to the loop top with the step in the slot.

```c
for (i = 1;; i++) {
    if (i >= 0x11) {
        return -1;
    }
    slot = (START + i) % 16;
    if (slots[slot] != NULL) {
        if (busy(slot)) { continue; }
        if (stamps[slot] == now) { continue; }
        ...
    }
    break;
}
if (i < 0x11) {
    START = slot;
    return claim(slot);
}
return -1;
```

Scores under that profile (fast_judge): the exit in the `for` header 1520 to 1965; `while (1)` with `i++; continue;`
660 (positive guard after the loop) or 980 (`if (i >= 0x11) return -1;` after it); the `for` with `break` instead of
`return -1` at its head 1520; the source above 0. The `while` to `for` step is decomp-repair
`endless_loop_continue_step_for`; the guard after the loop is `tail_exit_guard_first` (320 -> 0).

Failed: from the saved m2c draft (goto loop, KMC) no spelling was tuned; the loop was written from the target. One
function, so the loop shape is an observation for others.
