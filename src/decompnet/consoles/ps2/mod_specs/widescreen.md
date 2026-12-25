# Widescreen (16:9)

PlayStation 2 projection: the game's own perspective matrix; some games already have a 16:9 option.

---

- Look first for an existing setting: many games read the system's screen type (`sceScfGetAspect`, or a value of
  the configuration read at boot) or have a 16:9 option in their menu. Turning that on everywhere, or making it the
  default, is the whole mod when it exists.
- Otherwise the projection is a 4x4 matrix built by the game or a middleware call (a "perspective" or "view screen"
  function taking a field of view or screen distance and an aspect, as `sceVu0ViewScreenMatrix` does with its
  screen half-sizes). Change the horizontal term.
- Clipping is done on VU1 against guard-band limits in the same clip space, and the game's own culling uses the
  camera's frustum planes: rebuild the planes from the new aspect where they are made.
- The HUD is drawn in screen coordinates through the game's 2D layer.
