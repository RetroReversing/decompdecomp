---
title: A counted table search clears its index before the empty test and shares one miss return
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 22-instruction N64 leaf: read a `u16` count, return 0 when it is zero, else walk 16-byte records with a `u16` index
until a halfword equals a byte key, returning 1 or 0. The saved best was at 10 after 27 attempts, two register moves
exchanged: the target has the index's `move $v1, $zero` in the delay slot of the count's `beqz` and `move $a1, $v0`
(the count) after the key's `lbu`; ours had them the other way round.

The source change, from the saved best (10 -> 0, the app's judge):

    i = 0;                          /* before the test, not after the key */
    if (n == 0) { goto end; }
    key = p[0x13];
    do {
        if (T[i].f0 == key) { return 1; }
        i++;
    } while (i < n);
    end:
    return 0;

The best had `if (n == 0) { return 0; } key = ..; i = 0; do { if (T[i].f0 != key) { i++; if (i >= n) { return 0; } }
else { return 1; } } while (1);`, with the count read through an inline function (not needed). The two matched
neighbours of the function in its file have the target's shape: reading them first gave it at the first compile.
decomp-repair rule `counted_search_early_index_shared_miss` makes the step in one child, from the best and from the plain
`do`/`while` spelling (475).

Failed: the index cleared first with the old loop 205; the new loop with the index after the key 475; both changes with
`return 0;` written twice in place of the shared label 475; the index cleared after the guard with the shared label
300 (`beql` with the result's `move` in its slot); a plain `for` 330.

Verified on one function; the scores of the parts are controlled (one change at a time from the known solution). Which
pass keeps the moves apart was not traced.
