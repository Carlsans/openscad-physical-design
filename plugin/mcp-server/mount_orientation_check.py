"""
Checks whether a mounting hole's axis actually points the direction a real
mounting screw/bolt would need to travel -- the check that would have caught
a real mistake in this project's own wall-bracket design: mounting holes
were drilled through the bracket's DEPTH (parallel to the arm), not through
the mounting PLATE'S THICKNESS (perpendicular to the wall-contact face). A
screw through a hole oriented that way pokes out the side of the part and
never reaches the wall at all -- a functional/purpose failure invisible to
every other check in this toolkit (mesh validity, slicing, strength,
assembly motion all pass a bracket with holes drilled in the wrong
direction, because none of them know what the holes are FOR).

This is not a geometry-validity question -- it's a question of whether the
geometry is consistent with a STATED real-world intent (this face touches a
wall/drawer-front/panel; this hole's axis is where a fastener travels). The
intent has to be given explicitly (there is no way to infer "this is the
mounting face" from the mesh alone) -- the value of this check is making
that intent explicit and then verifying the geometry actually matches it,
rather than trusting it was done right by eye.
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass
class MountOrientationResult:
    aligned: bool
    angle_deg: float
    angle_tolerance_deg: float
    mounting_face_normal: list
    hole_axis: list
    message: str


def check_mount_hole_orientation(
    mounting_face_normal,
    hole_axis,
    angle_tolerance_deg: float = 5.0,
) -> MountOrientationResult:
    """
    mounting_face_normal: 3-vector, the outward normal of the face that
        contacts the wall/panel/drawer-front/etc. (the surface the fastener
        must pass through to reach whatever is behind it).
    hole_axis: 3-vector, the direction of the hole's centerline (as drawn --
        e.g. the axis passed to OpenSCAD's `cylinder()`/rotate before
        subtracting it, not something recovered by inspecting a mesh).
    angle_tolerance_deg: how far from parallel (0 deg) or anti-parallel
        (180 deg) the hole axis may be and still be considered correctly
        oriented -- direction sign doesn't matter, only whether the hole
        actually runs through the face's own thickness.

    A hole meant to take a mounting fastener through a given face must run
    ALONG that face's normal (parallel to it, either sign) -- anything else
    means the fastener travels across the face instead of through it, and
    physically cannot reach whatever the face is supposed to attach to.
    """
    n = np.asarray(mounting_face_normal, dtype=float)
    a = np.asarray(hole_axis, dtype=float)
    n = n / np.linalg.norm(n)
    a = a / np.linalg.norm(a)

    cos_angle = np.clip(np.dot(n, a), -1.0, 1.0)
    angle = np.degrees(np.arccos(abs(cos_angle)))  # abs() -- parallel or anti-parallel both count as aligned

    aligned = angle <= angle_tolerance_deg

    if aligned:
        message = (
            f"OK: hole axis is {angle:.1f} deg from the mounting face's normal "
            f"(within {angle_tolerance_deg} deg tolerance) -- a fastener through "
            f"this hole travels through the face's own thickness, as intended."
        )
    else:
        message = (
            f"WRONG AXIS: hole is {angle:.1f} deg off the mounting face's normal "
            f"(tolerance {angle_tolerance_deg} deg). A fastener through this hole "
            f"travels ACROSS the face instead of through it -- at 90 degrees off, "
            f"it exits the side of the part and never reaches whatever the face "
            f"is meant to attach to. Reorient the hole to run parallel to "
            f"mounting_face_normal."
        )

    return MountOrientationResult(
        aligned=aligned,
        angle_deg=float(angle),
        angle_tolerance_deg=angle_tolerance_deg,
        mounting_face_normal=n.tolist(),
        hole_axis=a.tolist(),
        message=message,
    )


# Alias -- matches the MCP tool's own name (mount_orientation_check in
# server.py), which doesn't match this function's real name
# (check_mount_hole_orientation). A real round-trip was lost this project
# to guessing check_mount_orientation before this existed.
check_mount_orientation = check_mount_hole_orientation
