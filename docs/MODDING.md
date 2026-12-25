# Mods: the Modding tab

A project's **Modding** tab makes mods of its game: small C files that replace the game's functions or run code
around them. A mod is written against N64Recomp's mod API and kept in the layout of N64Recomp's mod template, so one
source has two ways to run:

- **under a recompiled port's mod loader** (N64Recomp and N64ModernRuntime): Build makes the `.nrm` file the port
  loads, and Export writes the mod's source with the game's reference symbols, ready for N64Recomp's mod template;
- **built into the decomp's own C**, with no recompiler: the port's build takes the enabled mods (Play with mods),
  and any project can export its modded source for its own build.

The second way works on every console and in both modes, because a mod only names game functions and every project
has those. ROADMAP.md, "What works where", has the rows; what isn't built yet is under "Mods: what comes next".

## A mod

```
my_game_faster_text/
  mod.toml        the manifest: id, version, name, authors, game id, the mods it needs
  src/*.c         its code
  include/*.h     its own headers
```

Mods are the user's files: `mods/` in a ROM project's folder, `.decomp-wtf/mods/` in a project that has its own
checkout (beside the app's other state, so the decomp's tree stays as it was). Edit them in the tab or in any editor;
the tab reads the folder each time it opens. `mod.toml` has the keys `RecompModTool` reads (`[manifest]`, `[inputs]`).

## The API

Include `modding.h` and the game's own header for its types.

| Write | What it does |
|---|---|
| `RECOMP_PATCH ret name(args) { … }` | Replaces the game's function `name`. Every caller reaches the mod's. |
| `RECOMP_HOOK("name") void f(args) { … }` | Runs each time `name` starts, with its arguments (or with none). |
| `RECOMP_HOOK_RETURN("name") void f(void) { … }` | Runs as `name` returns; `recomphook_get_return_s32()` and its siblings read the result. |
| `RECOMP_EXPORT ret f(args) { … }` | Offers a function to other mods. |
| `RECOMP_IMPORT("mod_id", ret f(args));` | Uses a function another mod exports. `"*"` is the recompiler's runtime, `"."` the mod itself. |
| `RECOMP_DECLARE_EVENT(on_x(args));` | Declares an event: calling `on_x(…)` calls every callback registered for it. |
| `RECOMP_CALLBACK("mod_id", on_x) void f(args) { … }` | Registers a callback for a mod's event. |

`RECOMP_FORCE_PATCH` is read as `RECOMP_PATCH`.

Written as N64Recomp's own `modding.h` takes it, so the same file builds both ways: an event has no return type
(`RECOMP_DECLARE_EVENT(on_x(s32 a));`, the header adds `void`), a mod names itself `"."` and never by its id, and
what comes from the runtime is imported before it is used, the result readers too:
`RECOMP_IMPORT("*", s32 recomphook_get_return_s32(void));`. The tab's checks refuse the first two.

## Specs: a mod written from what you ask for

A mod can have a **spec**: what it should do, in your words ("run at 60 frames a second without playing faster;
done when…"). A helper writes the mod's C from it, and changing the spec is how the mod is changed later.

- **New mod** has "Start from": the common specs for the project's console (60 frames per second, Widescreen, Skip
  the intro), each a starting point to edit, or your own words. A mod made with a spec gets no example hook; the
  launcher opens on the helper that writes it.
- A mod's editor has its spec above its files. **Save spec and start a helper…** opens Start agents on *Write mods
  from their specs*; the helper works through every mod whose spec is waiting. The mod's row says where its spec
  stands: waiting, being written, written, or not met.
- The helper claims a mod, reads the spec and the project's functions, writes the files, and ends in one of two
  ways, both recorded beside the spec and shown under it: **written**, with a summary of what the mod changes and
  what the spec asked for that it doesn't do; or **not met**, with what it found and what would unblock it (a
  function to match first, a spec that fits how the game works). It can't finish a mod whose checks fail, that
  doesn't compile where this computer can tell, or that changes nothing.
- Change the spec and it waits again: the next helper gets what changed in the spec, the mod as it is and what the
  last one said. **Have a helper try again** does the same without a change.
- The files stay yours: edit the C by hand at any time. A mod with no spec is written by hand and never waits.

A helper can't run the game. A written mod has passed the tab's checks (and, in an N64 ROM project with the build
tools installed, compiles for N64Recomp); whether it does what the spec asks in play is for you to try, with Play
with mods or the built `.nrm`.

The common specs are Markdown files: shared ones in `mods/specs/`, and a console's additions in
`consoles/<id>/mod_specs/` (a file of the same name adds an "On the <console>" section: how a frame is paced or a
picture is projected there; one with nothing after its `---` says the spec isn't offered there, as widescreen
isn't on a handheld). They name no game's functions: finding those in the project is the helper's work. The spec
and its record (`spec.md`, `spec.json` in the mod's folder) travel in the shared zip.

A project keeps specs of its own as well. **Keep as a reusable spec…**, beside a mod's spec and in New mod, asks
for a name and a one-line summary and saves the spec in the project (`_specs/<id>.md` in its mods folder, the same
Markdown format); "Start from" lists the project's specs first. Keeping one again under the same name replaces
it, which is how a kept spec is improved. One named as a common spec ("Widescreen") takes the common one's place
in that project, for a game whose version of it you have worked out; **Remove this kept spec** brings the common
one back. A kept spec may name the game's functions: it is this game's. A mod made from one has its own copy, so
changing or removing the kept spec changes no mod.

## Checks

The tab reads each mod's source as text (`mods/api.py`), without compiling it, and lists every use of the API with
the game function it names; a function the project knows links to its function view. A mod with a problem is left
out of a build **whole**: a game running half a mod is harder to debug than one without it. What is checked:

- a patched or hooked function exists in the project; a hooked one has matched C (below);
- one function has one replacement, and a replaced function has no hooks (N64Recomp refuses both too);
- an entry hook takes the function's arguments or none, a return hook none;
- an import names a function the other mod exports, a callback an event it declares, and that mod is turned on;
- two mods don't define a function of the same name (one native build has one namespace).

## Built into the decomp (`mods/native.py`)

N64Recomp's loader swaps functions at run time. A native build does the same to the source before it compiles, so
the mod's C is unchanged:

- **Patch:** the game's own definition of `f` is renamed `mod_original_f`, and the mod's `f` is the one every caller
  reaches. A function with no C in the project yet is simply defined by the mod (in the port, the mod's C then stands
  for the original's recompiled or interpreted code).
- **Hook:** the game's `f` is renamed the same way and a new `f` with its exact head is written beside it, in its
  own file where its types are known. It calls the entry hooks, the original, then the return hooks. So a hook needs
  the function's matched C: an unmatched function can be replaced, not wrapped.
- **Event:** the file that declares the event gets its definition, calling the callbacks in the order their mods
  were turned on.
- **Export and import** are plain C functions and prototypes.

`modding.h` there defines the macros as nothing. What differs from a recompiled port:

- The recompiler's runtime functions (`RECOMP_IMPORT("*", …)`: `recomp_printf`, `recomp_alloc`…) and its own events
  (`RECOMP_CALLBACK("*", recomp_on_init)`) have no native copy. The tab notes the events; a call of a runtime
  function is an import the port's host logs and skips.
- A function the compiler inlined into another is still inlined there: its copy inside the caller isn't hooked.
- A mod's config options and native libraries aren't read.

### Play with mods (the port)

On a console whose port plays its C (the N64), **Play with mods** builds the enabled mods into the port
(`port/wasm/build.gather`'s `mods`, `app/mods.build_plan`): in a build folder of its own, `port/wasm/build-mods/`,
with its own save files. Play's own build stays the game as it was made, which Check pictures, Check behaviour and the
rest compare with the console. A game file a mod changed must compile: unlike a saved file, it never falls back to
the original's code, or its hooks would be lost without a word.

### Modded source (any project)

**Export modded game source** writes a zip with the game's changed source files at their own paths (`changed/`) and
the mods' C with `modding.h` (`mods/`), to copy over a checkout and add to its build. The project's own files are
never written. A console build of modded source needs code that can move (Porting, Check shiftability).

## Sharing

**Export to share** writes `<id>-<version>.zip` to Downloads: `mod.toml`, `src/`, `include/` and, where the console's
recompiler has a mod loader (`Console.recomp_mods`; the N64: `consoles/n64/recomp_mods.py`), a README and `syms/`,
the game's reference symbols written from the project's split (names, addresses and sizes of functions and data,
never code or data). The exported `mod.toml` names them; the folder's own stays as its author wrote it.

**Import a shared mod** takes that zip, or a zip of an N64Recomp mod's source folder: only a manifest, C and headers
are read, as text, within the size a mod's source has. An imported mod is off until it is turned on.

A mod never contains the game: its C names the game's functions and variables, and that is all.

## Building for N64Recomp

A mod's ⋮ menu has **Build for N64Recomp (.nrm)** in an N64 ROM project (Linux and macOS). It does what the mod
template's Makefile does, with pinned tools and nothing from the PATH (`consoles/n64/recomp_mods.py`, `build`):

1. each file of `src/` is compiled for MIPS by the pinned Zig's clang (`zig clang -target mips`, the template's
   flags), with the template's `modding.h`, the mod's `include/`, and the project's shared header as `common.h`
   (given to a file that doesn't include it, as the port's build does);
2. the objects are linked by Zig's `ld.lld` with the template's `mod.ld`;
3. `RecompModTool` (pinned as `recompmodtool`: the same N64Recomp source as the recompiler, built on first use)
   reads the result against the game's reference symbols from the project's split.

The file is saved in Downloads as `<id>.nrm`; a recompiled port of the game loads it from its mods folder. The log
shows the compiler's and the tool's own messages: C that doesn't compile, a function the game doesn't have, a mod
imported from but not listed under "Needs these mods". The first build installs the tools, most of a minute.

Checked here: a mod using every part of the API builds, and the file holds what `RecompModTool` wrote. Not checked:
loading one in a recompiled port, which needs a port of a game made from the same split (the port's `game_id` and
its symbols must be the mod's). `RecompModTool` packs with the system's `zip`; the app packs the three files it
wrote itself, so a computer without `zip` builds too.

## Where the code is

- `mods/manifest.py`, `mods/api.py`, `mods/native.py`, `mods/store.py`: console-neutral, text in and text out.
- `app/mods.py`: a project's functions and C for the checks (`Game`), the exports, and the port's build plan.
- `mods/common_specs.py`, `mods/specs/`, `consoles/<id>/mod_specs/`: the common specs. `app/mod_agents.py`: the
  helpers that write a mod from its spec (the `mods` task, its tools `claim_mod`, `get_mod`, `write_mod_file`,
  `delete_mod_file`, `finish_mod`, `release_mod`, and `guide("mods")`, `app/guide/mods.md`).
- `Console.recomp_mods`: what a console's recompiler needs for a mod (`consoles/n64/recomp_mods.py`).
- `app/routes/projects.py` (`/api/mods`, and `mods` on `/api/play`), `app/static/js/modding.js`.
- Tests: `tests/test_mods.py`, `tests/test_mod_specs.py`, `tests/gui_modding.js`.
