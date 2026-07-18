# Object description template — maximum real-world content in words, before any geometry

Fill this in plain physical language before writing a single line of OpenSCAD. The point is to force out the real-world facts that no geometric check can recover later — every recent user-caught bug (holes into the wall, a clip that couldn't admit a USB plug, a rack sized to an assumed neck) traces to a fact that belonged in this description and wasn't there.

Worked example (a wall coat peg, in exactly this style):
> Wall peg used to suspend a coat by gravity. Anchored to the wall with screws; plate flat on the wall; plate faces the wall. Screw holes perpendicular to the wall, at the 2 equicenters of the plate. The coat's loop or collar drops over the peg from above; the peg tip turns up so it can't slide off. Load ~2kg hanging down at the peg tip. Nothing may project behind the plate's wall face.

## Template

- **Purpose & gravity story** — one sentence: what holds what up, and which way gravity acts on it. ("X suspends Y by gravity"; "Y rests on X"; "X clamps Y against Z".)
- **Real counterpart objects** — every real object this part touches, with measured dimensions (measure, don't guess — an assumed dimension sank a whole design once). If the object exists in `lib/counterparts.scad`, name the module; if not, consider adding it — the same model then serves as subtraction tool AND fit-test body.
- **Contacts** — which face of this part touches which surface of what. ("Plate face against the wall"; "collar's top face against the shelf underside".)
- **Fasteners** — type, count, direction of travel, and the position rule in words. ("Two #8 wood screws, perpendicular to the wall, at the 2 equicenters of the plate.")
- **Insertion & removal motions** — how each counterpart object gets in and out, as a straight-line path with an axis, including the LARGEST rigid feature that must pass ("the USB plug, not the cable"; "the band, not the lid"). Note where the retention axis differs from the insertion axis — it must, wherever an undercut exists.
- **Loads** — magnitude and direction, in the LOADED state, plus the rough human abuse case (the shove, the bump, the overfull jar).
- **Keepouts** — planes or volumes nothing may cross (the wall behind, the shelf above, the drawer's closing path).

Each line of this description maps to a runnable check (`mount_orientation_check`, `drop_fit_check`, `strength_check`/`stability_check`, `keepout_plane_check`, `thin_section_check`) — write the words first, then let the words pick the checks.

## The subtraction corollary

When the counterpart object's own shape defines the cavity (a jar in a rack, a cable in a clip), consider designing by SUBTRACTION: model the real object (from `counterparts.scad`), sweep it along its insertion path, subtract it from a solid block. Retention features then EMERGE from the object's real undercuts instead of being hand-drawn — but only if the real object HAS an undercut along that sweep (a mason jar's band overhangs its neck: hangable; a plain cylinder swept axially: nothing to catch, impossible to hang — in that case, design a CUSTOM mating part that adds the undercut, e.g. a printed cover with a purpose-built flange).
