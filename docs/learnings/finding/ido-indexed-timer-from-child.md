---
title: IDO schedules an indexed halfword store directly after publishing a child
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 22-instruction N64 state setter publishes its child pointer and copies the child's selection halfword to the parent. The target reloads the parent selection, uses it as an index into an unsigned halfword table, writes the result to a signed word timer, and stores a callback in the return delay slot.

The inherited source used a raw byte-offset expression for the timer lookup and assigned the address of a data global to the callback field. The target's paired relocation identifies the callback function, and the indexed `lhu` identifies the table's element width. Declaring the table as `u16[]`, assigning its indexed value directly to the timer, and reading the child's selection through the published global reproduced the target. Both a typed record and direct byte-offset field accesses scored 0, improving the saved app score of 480 under the same profile.

Putting the index and the table result in separate locals scored 85 and 75 respectively. Reading the selection through a child local scored 825 and changed both global address materialization and register allocation. Caching the address of the root global also scored 0 while keeping the fresh root reads.
