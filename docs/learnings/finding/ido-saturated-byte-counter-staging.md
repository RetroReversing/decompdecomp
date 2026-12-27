---
title: IDO keeps a saturated byte counter in the target register after a compound add
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 44-instruction N64 state update adds two to an unsigned-byte member and saturates the result at 255. It also conditionally writes a halfword in a nested record before passing data from that record to a helper.

With typed fields and a staged metadata pointer, the source scored 150. Direct member accesses across the conditional store restored a target pointer reload and scored 110 with register differences. Splitting `value = owner->step + 2;` into `value = owner->step; value += 2;` while keeping the staged metadata pointer scored 100, with only the reload still missing. Using both changes scored 0.

The unsigned byte is promoted to a signed word before addition. Its largest intermediate value is 257. Splitting the expression preserves that range and produces an in-place `addiu` on the register that received the `lbu`.
