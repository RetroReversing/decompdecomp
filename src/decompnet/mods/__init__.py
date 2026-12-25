"""Mods of a game: a project's Modding tab (docs/MODDING.md).

A mod is a folder in the layout of N64Recomp's mod template: `mod.toml` (its manifest) and C in `src/` that changes
the game through N64Recomp's mod API: `RECOMP_PATCH` replaces a function, `RECOMP_HOOK` and `RECOMP_HOOK_RETURN` run
code as one starts and returns, `RECOMP_EXPORT`/`RECOMP_IMPORT` share functions between mods, and
`RECOMP_DECLARE_EVENT`/`RECOMP_CALLBACK` are events. One source, two ways to run it:
- under a static recompiler's own mod loader (N64Recomp: the console's `Console.recomp_mods` says what its export
  adds, such as the game's reference symbols);
- compiled into the decomp's own C (`native.py`), on any console and in both modes: the same macros, with the
  patched function's own definition set aside and the hooks called around it.

Nothing here knows a console, the app or a project's database: it reads and writes text.
- manifest.py: `mod.toml`, read and written as N64Recomp's RecompModTool takes it.
- api.py: the API's macros found in a mod's C (`scan`), function signatures, and the header a native build uses.
- native.py: the game's C with a set of mods applied (`apply`).
- store.py: a project's mods as folders on disk (create, read, write, delete), and the zip people share.

`app/mods.py` joins these to a project (its functions, its save, Play), and `app/routes/projects.py` serves the tab.
"""
