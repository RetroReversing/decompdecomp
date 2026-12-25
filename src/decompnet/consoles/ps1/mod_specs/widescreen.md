# Widescreen (16:9)

PlayStation projection: the GTE's projection distance and scale, not a matrix with an aspect.

---

- There is no perspective matrix. The GTE divides by depth using the projection distance set by `SetGeomScreen(h)`
  and adds the offset from `SetGeomOffset(x, y)`. The aspect comes from the scale of the camera's rotation matrix:
  narrow the X row of the view matrix by 3/4 (multiply its three terms by 3072/4096) where the camera's matrix is
  built or just before `SetRotMatrix`, so each object is drawn narrower and more fit across.
- A game that scales with `ScaleMatrix` on its view matrix already has the place; one that sets the GTE control
  registers itself (`ctc2`) sets the same nine terms.
- Clipping and culling are the game's own: tests against the screen's width (320, or half of it) in the code that
  rejects objects and polygons before they are added to the ordering table. Widen them by 4/3.
- 2D is drawn as sprites and tiles (`SPRT`, `TILE`, `POLY_FT4`) at screen coordinates and is not affected by the
  rotation matrix, so it stays its size.
