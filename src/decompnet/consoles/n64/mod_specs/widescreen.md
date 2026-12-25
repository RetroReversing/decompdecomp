# Widescreen (16:9)

N64 projection: guPerspective's aspect, the viewport and the scissor.

---

- The projection is almost always made by libultra's `guPerspective` or `guPerspectiveF` (arguments: matrix, a
  pointer for the perspective normalisation, field of view in degrees, aspect, near, far, scale). The aspect is the
  fourth; games pass 4.0f/3.0f, 1.3333f or the screen's width over its height (320.0f/240.0f). A game with its own
  matrix code builds the same matrix: the term to change is the X scale, cot(fov/2) / aspect.
- The viewport is a `Vp` (`gSPViewport`) whose scale and translate are in quarter pixels (320x240 is 640, 480); the
  scissor is `gDPSetScissor`. Leave both at the screen's size: the wider scene is squeezed into the same picture and
  the display stretches it.
- Culling is often a hand-written frustum test in the game's own code, comparing against the 4:3 half-width, and
  sometimes `gSPCullDisplayList` with bounding volumes. Widen the game's own test.
- The HUD is usually drawn with `gSPTextureRectangle` and screen coordinates from a few layout functions; shrink its
  width by 3/4 around each element's anchor so it is not stretched, where those positions come from one place.
- A recompiled port's renderer may offer its own widescreen: this mod is what makes the game cull and lay out for it.
