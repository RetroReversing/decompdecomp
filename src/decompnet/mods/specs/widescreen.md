# Widescreen (16:9)

Shows more of the world on each side on a 16:9 display, with nothing stretched.

---

## Goal

The 3D scene is drawn for a 16:9 picture: the same height as before and a third more width, so round things stay
round. The HUD and menus keep their shape; HUD elements that sit at the screen's edges stay at the edges.

## What to find

1. Where the camera's projection is made: the aspect ratio (4:3, or 1.3333) or the field of view given to the
   function that builds the perspective matrix, and any place the screen's width and height are kept.
2. The viewport and scissor: the rectangle the scene is drawn in.
3. What decides whether an object is on screen (culling against the view's sides), which would otherwise make things
   pop in at the new edges.
4. Where the HUD and 2D elements get their positions.

## How to change it

- Make the projection's aspect 16:9 (multiply the horizontal extent by 4/3), in the place every camera goes through
  if there is one, with a patch or a hook there.
- Widen culling by the same factor.
- Leave 2D elements at their size. Move the ones anchored to the left and right edges out to the new edges if their
  positions come from one place; if not, leave them and say so.
- Make the ratio an option of the mod (`write_mod_options`), so the player changes it as the game runs: an Enum with
  id `aspect`, choices `4:3`, `16:10`, `16:9` and `21:9`, default `16:9`. Read it each time the projection is made
  and work the width and the culling out from it; `4:3` gives the game's own picture back.

## Done when

- The mod's checks pass and it builds.
- The summary says what was changed and what was left: screens still drawn 4:3 (menus, cutscenes with their own
  camera), HUD elements not moved, effects drawn in screen space that are now too narrow.

## Notes

This changes what the game draws, not what the display does: the picture is still the console's resolution, and the
player's display or emulator stretches it to 16:9. A mod loader that renders at another aspect itself needs only the
projection and culling.
