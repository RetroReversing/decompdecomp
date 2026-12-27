---
title: Pass the descriptor address through the message pointer formal
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

A 51-instruction N64 resource-transfer routine fills a descriptor from an
indexed source table and destination ring, then sends its address to an OS
message wrapper. The saved source had a two-point difference: the entry and
exit adjusted a 0x30-byte frame instead of 0x20 bytes. The descriptor spill
already occupied the target's slot at 0x18.

A typed rewrite uses indexed 20-byte descriptors and eight-byte source
records directly. The one explicit local keeps the destination from the
ring until after the ring index advances. Keeping the old integer formal and
casting the descriptor address at the call scored 105. Changing that formal
to a pointer and passing the address directly reached linked-byte equality.
Both the descriptor-pointer and generic message-pointer declarations scored
0. The wrapper's direct forwarding to the OS message routine establishes
what the word represents.

The first fully typed rewrite, which retained separate descriptor, source
record and age locals, scored 19. Removing only the age local scored 17.
Using nested scopes for the remaining address locals also scored 17. In the
exact rewrite the compiler reused the indexed descriptor address across the
call with the original spill slot and shorter frame.
