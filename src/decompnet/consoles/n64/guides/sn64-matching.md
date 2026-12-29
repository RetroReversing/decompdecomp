# SN64 source shapes (GCC 2.8.1, -O2)

Rules measured on one SN64 game by the Resident Evil 2 decompilation (PandaPandel/Resident-Evil-2-N64-Decomp,
`canon-decompilation-tools/SN64_NOTES.md`, CC0), condensed. Not re-measured with the app's packs: treat each as
something to try, and judge it. Most hold for any GCC 2.8.1.

Order that works: fix types, symbols and prototypes around the function, measure again, and only then look for a trick.

## Types and symbols
- A symbol inside a struct or array is not an object of its own: a store to an array element counts as "in a struct"
  for the scheduler, a lone global's does not, which changes which loads may move past it.
- `G.field` differs from `g->field`: past the first 32 KB, `G.field` makes a long address (`lui`, `addu`, `%lo`); a
  cast pointer gives one `%lo(G + offset)`.
- Write repeated records as arrays and loop over them, not as fifty flat fields.
- A wrong callee parameter count, width or return type looks like a register problem: check prototypes first.
- One wide parameter ahead of narrow ones lets the scheduler move the whole entry block.
- An argument written `(u16) (x | 0x200)` means the parameter is `u16`.

## What the front end folds
- Tests of neighbouring members in one aligned word become one wide read (`a->x == 4 && a->y == 9`). A wide read with
  a mask in a draft is often two plain tests.
- `x-- == 0` folds to `--x == -1`. A C++ file that tests first and then counts down had `u32 n; while (n-- > 0)`.
- `-(a - b)` folds to `b - a`; `(a + 37) + b` is regrouped as `a + (b + 37)`; on narrow types `x * 2` may read with
  `lh` where `x << 1` and `x + x` use `lhu`.
- `&p[n] + n`, `&p[n * 2]`, `s->arr[i][j]` and `arr[i + k]` all differ.
- One field copied to three places is one load and two `addu vX, vY, zero`.
- A .rodata string no code uses is a call behind a test found never true (an unsigned value below 0).

## Locals
- Invent no local: read the field again. A reread at a `case` label is the source's own.
- A default written first and then written again replaces most dead tests.
- Two loops with a walker of the same name each declared their own.
- A `char[]` local is rounded up to 8 bytes; frame space nothing uses is a declared, unused local.
- A table address in a statement of its own is made before the index is shifted; inside the indexing it comes after.
- A pointer that seems to live in two registers is an array read by its name each time.

## Scheduling
- A load into a value set once gets top priority and is placed as late as possible; a local set twice is exempt.
- Two loads in an order neither scheduling pass can give had a block boundary between them: usually a test whose two
  arms compiled to the same code.
- `do { } while (0)` stands for a macro or a repeated statement. A real macro has to fit every use of the name.
- A statement repeated in an else arm stops CSE and vanishes in the delay-slot pass. A tail several cases share was
  written in each; the compiler merges them.
- `case 2: return;` keeps its own arm; `case 2: break;` merges with the default. Case bodies out of numeric order are
  two cases with the same body.

## Register choice
- Across blocks: `floor(log2(uses)) * uses * 10000 / life`, loop uses counting double; ties go to the first declared.
- Inside a block: `floor(log2(uses)) * uses / life`; ties go to the first born. With exactly three candidates the
  comparison is wrong in the compiler itself, so a third one born in the block can change the winner.
- A constant or symbol address set once, and an unconverted parameter, count their life twice across blocks: copying a
  `void *` parameter into a typed local raises the local's priority.
- The loop optimizer's hoisting flips on one instruction more or less in the loop.
- `p++`, or `a = b = c = base; b += 8;`, adds uses that are later folded away and can reorder two pointers.
- Method: compile the plain form and the contrived one that matches, compare the allocation tables (compiler_passes),
  name the one decision that differs, then find ordinary code that turns it.

## Loops
- Label-and-goto loops in drafts are usually plain `do while` or `for` loops, and walkers are usually `array[j]`.
- In C++, a `for`/`while` whose body holds a block of its own keeps its test at the top. C rotates the same loop.

## Small forms
- A lone load with no use is a value stored back onto itself.
- `x = c ? 1 : -1`, `x += c ? r : -r` and `flags |= c ? 0x4A : 0` replace two-armed ifs.
- `volatile` in a draft is a guess until a repeated read or store proves it.

## C or C++
- Signs of C++: a function nobody calls that walks an array and does nothing (a global constructor); a destructor
  passed `2` that tests `flags & 1` before freeing; `new` of an empty class asking for 1 byte; uninitialised globals
  packed into .data in declaration order.
- Signs of C: uninitialised globals as `.comm`, each in a word slot of .bss.
- In C++, `if (A && B)` with side effects on both sides uses a hidden variable, `abs` needs `__builtin_abs`, and an
  unused `const` array is dropped.

## File boundaries
- An object starts on 16 bytes; a function that starts elsewhere was compiled in the same file as the one before it.
- A static from a header appearing twice in one object proves two original files.
