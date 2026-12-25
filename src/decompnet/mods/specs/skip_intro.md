# Skip the intro

Starts at the title screen or main menu, without the logos and the opening movie.

---

## Goal

After the console's own boot, the game goes straight to the first screen that takes input for play (the title screen
or the main menu). Publisher and developer logos, legal screens and the opening movie are not shown.

## What to find

1. The game's top-level state or scene: the variable or table that says which screen runs, and the function that
   changes it.
2. The states the logos and the opening use, in order, and the state they lead to.
3. Anything those screens set up that the rest of the game needs (loading sound banks, save data checks, the random
   seed, a language choice).

## How to change it

- Make the first state the game enters the one the intro leads to, with a hook where the state is first set or a
  patch of the logo screens' update functions that finishes them at once.
- Keep what the skipped screens set up: call it, or let the screen run for one frame and end.
- A save-data or controller check that asks the player something must still be shown.

## Done when

- The mod's checks pass and it builds.
- The summary names the states that are skipped and what they set up that is still done.
