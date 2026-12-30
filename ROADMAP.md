# Roadmap

What is next, in order, and why.

1. **An anatomist's review.** All 204 objects still carry `review_required`. The names and sides matter more than any
   drawing, and nobody qualified has checked them. The open questions are in
   [docs/anatomical-review.md](docs/anatomical-review.md).
2. **Trace the organs again.** The bones are traced one by one from their own figures. The 18 organs and tissues are
   still the first rough traces: some show neighbouring parts, some are cut by the edge of the plate, and both kidneys
   are the same drawing. This is the weakest part of the set.
3. **Trace the tibia again and clean the last labels.** The tibia is cut off along one side. A few bones still carry stray letters from the plate (C3, ethmoid, lacrimal, patella,
   zygomatic, vomer, palatine, maxilla, temporal, frontal).
4. **A first tagged release and an npm package.** Both need the owner's decision. The package is ready in
   `packages/js`; without a tag nobody can depend on a fixed version.
5. **More views.** A second view of the skull, pelvis and scapula would help teaching pages. Each view would be a drawing of
   an existing object, not a new identity.

Not planned: diagnostic use, or animal anatomy inside this registry. An animal set should have its own.
