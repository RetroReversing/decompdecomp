---
title: IDO read the same halfword as signed and unsigned at different uses
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A scene update passes an object index to a lookup that accepts a signed halfword. Later the same field supplies an inverted bit mask for a renderer call. The target uses a signed load for the lookup and an unsigned load for the mask.

The draft scored 2008. Restoring three complete double-precision coordinate copies and the verified lookup and renderer calls brought the score to 200. That candidate declared the field as signed and used signed loads at both sites.

Declaring the field as unsigned and casting to signed only at the lookup produced the target signed and unsigned loads. The mask passed as a word in the range 0 through 3. The resulting function scored 0, and the app verified all 107 linked instructions. A union with separate signed and unsigned halfword views also scored 0. Using a narrow declared renderer parameter added conversions and scored 400 with either field representation.

This is a one-function observation. When both load opcodes refer to the same two bytes, check what each use consumes before changing the field declaration. One unsigned field plus a use-specific signed cast can preserve both interpretations.
