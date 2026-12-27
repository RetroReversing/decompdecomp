---
title: IDO keeps a record table address in one register when the pointer advances in place
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
families: address_of_index_step_compound
---

A 53-instruction N64 renderer state update publishes its child pointer and computes a parent double from that record. If a selection changes, it stores the new halfword, rereads it as an unsigned index into the parent's halfword table, and copies the selected entry into a display field. The target loads the table pointer into a register and adds the scaled index to that same register.

The inherited active score was 925. A typed variant using the verified one-argument renderer helper and direct child publication scored 60 with `entry = &state->table[state->selection];`. Splitting that statement into `entry = state->table;` and `entry += state->selection;` fixed the address allocation and scored 0. The app applied the exact trial, and the existing pointer-step family extended with this typed member form independently generated a byte-identical candidate.

Retaining a separate child local with the same table step scored 85. Adding a separate previous-selection local to the address-of form scored 20. Moving the record's two global addresses into locals changed their allocation and produced scores of 425 or higher in the tested forms. The measurements apply to this function.
