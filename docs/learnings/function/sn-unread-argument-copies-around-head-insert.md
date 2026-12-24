---
title: an argument's unread stack copies around a call that takes a local's address
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 17-instruction N64 wrapper that links a
node after a list head held in a global. Frame 0x48; the parameter is stored to 0x18, 0x30 and 0x28($sp), the head to
0x38($sp), whose address is the call's second argument; after the call 0x28 is copied to 0x20 and 0x18 to 0x10. The
project's recorded profile was KMC gcc 2.7.2; the function is exact under plain SN GCC 2.8.1.

The source change, and the measured result before and after (scores, the judge used): five one-word records padded to
8 bytes, declared in stack order, then the head as a scalar:

    typedef struct { s32 a; s32 b; } H;
    H v, x, w, z, y;
    s32 head;
    x.a = node; y.a = node; z.a = node;
    head = G;
    listInsertAfter(node, &head);
    w.a = z.a; v.a = x.a;

m2c's draft 667, this form 0 (app judge, per-function profile). A matched sibling that reads the head from a member of
its parameter has the same five records: search look-alikes first.

Failed experiments that would otherwise be repeated: records of one 4-byte member scored 715; the same source under
KMC gcc 2.7.2 -O2 scored 120 (prologue and `$ra` restore order); the library's families on the draft reached 661.

What is controlled evidence and what is one function: one new match; the record shape is the same in several matched
neighbours.
