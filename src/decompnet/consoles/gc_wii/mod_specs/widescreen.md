# Widescreen (16:9)

GameCube and Wii projection: MTXPerspective's aspect; the Wii has a 16:9 setting games may already read.

---

- The projection is made by `C_MTXPerspective` / `MTXPerspective` (matrix, field of view in degrees, aspect, near,
  far) and loaded with `GXSetProjection`. The aspect is the third argument; change it where the camera passes it.
- A Wii game usually reads the console's setting with `SCGetAspectRatio` and already has a 16:9 path: making that
  path run always is the mod. A GameCube game has none unless it shipped with a widescreen option.
- The viewport (`GXSetViewport`) and scissor stay the screen's size.
- Culling is the game's own, against frustum planes or a cone built from the field of view and aspect: rebuild or
  widen it where it is made.
- 2D layouts are drawn with an orthographic projection (`C_MTXOrtho`, `GXSetProjection` with `GX_ORTHOGRAPHIC`);
  widening the orthographic width and re-centering keeps their shape.
