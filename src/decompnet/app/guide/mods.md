# Writing a mod from its spec

A mod is a folder of C in N64Recomp's mod format. You write its files with `write_mod_file`; the user wrote its
spec. The same source runs under a recompiled port's mod loader and built into the decomp's own C, so write only
what both take.

## The API

Start every file with `#include "modding.h"`. The game's shared header is given to the file when it is compiled, so
the game's types and the functions it declares are there; declare what it doesn't (`extern` a global by the name
the project has for it, a prototype for a function you call).

| Write | What it does |
|---|---|
| `RECOMP_PATCH ret name(args) { … }` | Replaces the game's function `name`. Use the function's own return type, name and arguments. |
| `RECOMP_HOOK("name") void f(args) { … }` | Runs each time `name` starts, with its arguments (same count and types), or with none. |
| `RECOMP_HOOK_RETURN("name") void f(void) { … }` | Runs as `name` returns. |
| `RECOMP_EXPORT ret f(args) { … }` | Offers a function to other mods. |
| `RECOMP_IMPORT("mod_id", ret f(args));` | Uses another mod's export. `"*"` is the recompiler's runtime. |
| `RECOMP_DECLARE_EVENT(on_x(args));` | Declares an event (no return type). Calling `on_x(…)` calls its callbacks. |
| `RECOMP_CALLBACK(".", on_x) void f(args) { … }` | Listens to an event: `"."` this mod's, `"other_id"` another's, `"*"` the runtime's. |

Rules the checks hold you to:

- A hook's function must have C in the project (it is matched). One without C can only be replaced whole with
  `RECOMP_PATCH`, which means writing all of it: read its assembly with `get_function` first, and prefer hooking a
  matched caller.
- A patched function is gone: nothing else can hook it, and your replacement can't call the original. To change
  one thing in a long function, copy its matched C into the patch and change that thing.
- A hook can't change the function's arguments or stop it running. To change what a function does with a value,
  patch it, or change the global it reads in a hook that runs before it.
- A return hook reads the result with `recomphook_get_return_s32()` and its siblings (`_u32`, `_s16`, `_u16`,
  `_s8`, `_u8`, `_ptr`, `_float`, `_double`), each imported first:
  `RECOMP_IMPORT("*", s32 recomphook_get_return_s32(void));`. It can't change the result.
- A mod's own static variables keep their values between calls: use them for state (a frame counter, a toggle).
- Name the mod's functions with a prefix of the mod (`widescreen_on_camera`): two mods can't define one name.
- The runtime's functions (`recomp_printf`…) and events (`recomp_on_init`) do nothing when the mod is built into
  the decomp's own C. Don't make the mod depend on them.

## Options: what the player can change

Anything the user or a player may want another value of (a ratio, a speed, a switch for half of the mod) is an
option, not a `#define`: it changes while the game runs, with no build. Declare all of the mod's options at once
with `write_mod_options`, in N64Recomp's manifest format:

```toml
[[manifest.config_options]]
id = "aspect"
name = "Picture shape"
description = "How wide the picture is drawn."
type = "Enum"                  # a choice; Bool (a switch), Number (min, max, step, precision, percent) or String
options = ["16:9", "21:9"]
default = "16:9"
```

Read one with `#include "recompconfig.h"`, which declares the functions (don't import them yourself):

- `recomp_get_config_u32("id")`: a Bool's 0 or 1, an Enum's choice counted from 0, a whole Number;
- `recomp_get_config_double("id")`: a Number with a fraction;
- `recomp_get_config_string("id")`: a String (a `char *`); give it to `recomp_free_config_string` when done.

Read it where it is used, each time, so a change shows at once. A value that can only be taken at start (a buffer's
size) says so in its description. The checks refuse a read of an id the mod doesn't declare. The default is what the
spec asks for.

## Finding what to change

A spec names a behaviour, not functions. Find the functions in this project:

1. `project_info` says how much of the game is matched; `list_functions` lists them with names and descriptions
   where they are polished. Search the names and descriptions for the subsystem first (camera, viewport, vi, frame,
   update, state).
2. For SDK functions the spec names (a perspective or wait-for-retrace call), find that function and then
   `get_callers` of it: the game's own callers are where the values come from.
3. Read each candidate with `get_function` before changing it. A function that only looks right by name is the
   usual mistake.
4. Where the project has them, `list_polished_globals` names RAM variables and `watch_in_emulator` shows which code
   writes one and what a function is called with on the user's ROM.

If what the spec needs isn't matched yet, say which functions in `release_mod`: the user can match them first.

## Writing it

- What the user may want to change is an option (above). Constants that follow from the game stay `#define`s with a
  comment each.
- One short comment per change saying what it is for: the user reads and edits this file.
- Change as little as does the job. A mod that replaces twenty functions is twenty places to be wrong.
- Every `write_mod_file` answers with the checks. A compile error names the file and line: fix it and write again.

## Ending

`finish_mod(mod, summary)` when the checks pass and the mod does what the spec's "Done when" says. The summary is
read by the user: what changed, in which functions, and plainly what the spec asked for that is not done. You
can't run the game, so say it is untested in play. `release_mod(mod, note)` when the spec can't be met here.
