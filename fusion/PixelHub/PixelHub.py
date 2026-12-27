"""PixelHub Fusion add-in.

Builds a new parametric Design document with three printable solids:
  Enclosure — empty rounded box, rear USB notches, side vents, slide rails,
              and one right-wall cable window into the lower compartment.
  Tray      — flat lid with rounded phone springs and snap dimples.
  Roof      — open-sided 45 deg louver canopy on four feet joined to the frame.

Command PixelHubBuild is on Design / Utilities / Add-ins. The command creates a new
document, validates sketches/features/solids, then writes PixelHub-R8.f3d and
a combined three-part plate and PixelHub-R8.audit.json to the project output folder. No dialogs.
"""

import json
import math
import os
import traceback
import zipfile
from xml.etree import ElementTree as ET

import adsk.core
import adsk.fusion


CMD_ID = "PixelHubBuild"
CMD_NAME = "PixelHub Build"
CMD_DESCRIPTION = "Build PixelHub enclosure, tray and roof, then export F3D, print 3MF and audit JSON"
WORKSPACE_ID = "FusionSolidEnvironment"
PANEL_ID = "SolidScriptsAddinsPanel"

ADDIN_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(ADDIN_DIR, "..", ".."))
OUTPUT_DIR = os.path.join(PROJECT_DIR, "output")
F3D_NAME = "PixelHub-R8.f3d"
AUDIT_NAME = "PixelHub-R8.audit.json"

TOL_CM = 1.0e-5
HORIZONTAL = adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation
VERTICAL = adsk.fusion.DimensionOrientations.VerticalDimensionOrientation
ALIGNED = adsk.fusion.DimensionOrientations.AlignedDimensionOrientation
NEW_BODY = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
JOIN = adsk.fusion.FeatureOperations.JoinFeatureOperation
CUT = adsk.fusion.FeatureOperations.CutFeatureOperation

# Principal and derived user parameters. Derived rows must follow their inputs.
USER_PARAMETERS = [
    ("enc_len", "167 mm", "mm", "Enclosure outer length"),
    ("enc_wid", "85 mm", "mm", "Enclosure outer width"),
    ("enc_hgt", "38.15 mm", "mm", "Enclosure outer height"),
    ("wall", "2.4 mm", "mm", "Wall and floor thickness"),
    ("corner_r", "6 mm", "mm", "Outer corner radius"),
    ("inner_r", "corner_r - wall", "mm", "Inner corner radius"),
    ("phone_len", "143.84 mm", "mm", "Naked Pixel 1 length"),
    ("phone_wid", "69.54 mm", "mm", "Naked Pixel 1 width"),
    ("phone_thk", "8.58 mm", "mm", "Naked Pixel 1 thickness"),
    ("usb_end_thk", "7.31 mm", "mm", "Pixel 1 USB end, on the right"),
    ("side_fit", "0.18 mm", "mm", "Tray running gap per side in the original shell"),
    ("runner_h", "0.2 mm", "mm", "Take up vertical play under the existing lips"),
    ("catch_r", "1.4 mm", "mm", "Side detent seat radius"),
    ("clip_gap", "0.25 mm", "mm", "Clearance behind the four compliant noses"),
    ("clip_preload", "0.2 mm", "mm", "Target diagonal spring deflection at a square bezel"),
    ("tray_thk", "3.2 mm", "mm", "Tray plate thickness"),
    ("tray_clear", "0.35 mm", "mm", "Tray-to-wall sliding clearance, each side"),
    ("travel", "11 mm", "mm", "Tray release stroke"),
    ("rail_len", "6 mm", "mm", "Short slide-rail length"),
    ("rail_h", "2.4 mm", "mm", "Lower rail height"),
    ("rail_proj", "2.6 mm", "mm", "Rail projection into the cavity"),
    ("lip_proj", "1.75 mm", "mm", "Upper guide projection"),
    ("rail_y1", "15 mm", "mm", "Front slide-rail Y on the enclosure"),
    ("rail_y2", "40 mm", "mm", "Rear slide-rail Y on the enclosure"),
    ("rail_y3", "62 mm", "mm", "Rear support-rail Y on the enclosure"),
    ("lip_h", "2.2 mm", "mm", "Upper retaining-lip height"),
    ("lip_clear", "0.35 mm", "mm", "Vertical clearance above the tray"),
    ("snap_h", "0.45 mm", "mm", "Gentle snap-detent height"),
    ("air_gap", "5 mm", "mm", "Phone back ventilation"),
    ("win_span", "18 mm", "mm", "Right-wall cable window length along Y"),
    ("win_h", "13 mm", "mm", "Right-wall cable window height"),
    ("win_off", "15 mm", "mm", "Window center height above the floor top"),
    ("plug_wid", "13 mm", "mm", "USB-C plug width for threading the window"),
    ("plug_thk", "10 mm", "mm", "USB-C plug thickness for threading the window"),
    ("notch_w", "8 mm", "mm", "Rear USB cord notch width"),
    ("notch_h", "14 mm", "mm", "Rear USB cord notch depth from the top"),
    ("notch_gap", "18 mm", "mm", "Gap between the two rear notches"),
    ("vent_slot", "10 mm", "mm", "Side vent slot length"),
    ("vent_h", "3 mm", "mm", "Side vent slot height"),
    ("vent_gap", "4 mm", "mm", "Gap between side vents"),
    ("vent_margin", "18 mm", "mm", "Solid wall at each vent-row end"),
    ("vent_z", "7.5 mm", "mm", "Side vent bottom height"),
    ("roof_clear", "12 mm", "mm", "Clearance from phone screen to roof"),
    ("foot_x", "3.7 mm", "mm", "Roof foot length along X, joined to the side bars"),
    ("foot_y", "9.5 mm", "mm", "Roof foot width along Y, joined to the front/rear bars"),
    ("hook_w", "12 mm", "mm", "Roof catch beam length"),
    ("hook_x", "38 mm", "mm", "Roof catch left edge, beside the phone and clear of the grip"),
    ("hook_beam_y0", "2.1 mm", "mm", "Front catch beam front edge on the tray"),
    ("hook_beam_d", "1.6 mm", "mm", "Catch beam depth"),
    ("hook_toe_y0", "1.45 mm", "mm", "Front catch toe front edge on the tray"),
    ("hook_toe_d", "2.25 mm", "mm", "Catch toe depth"),
    ("hook_sock_y0", "1.9 mm", "mm", "Front catch socket front edge on the tray"),
    ("hook_sock_d", "2.75 mm", "mm", "Catch socket depth"),
    ("hook_press", "0.7 mm", "mm", "Inward squeeze of each roof catch"),
    ("slit_w", "1.2 mm", "mm", "Tray spring-slit width"),
    ("slit_x", "3.6 mm", "mm", "Left spring-slit inset from the tray edge"),
    ("slit_len", "24 mm", "mm", "Tray spring-slit length"),
    ("detent_inset", "8 mm", "mm", "Detent inset from the tray rear edge"),
    ("frame_t", "5 mm", "mm", "Roof frame bar thickness"),
    ("louver_thk", "frame_t", "mm", "Louver thickness"),
    ("louver_angle", "45 deg", "deg", "Louver inclination"),
    ("rib_w", "3 mm", "mm", "Cross rib width"),
    ("frame_h", "9.2 mm", "mm", "Roof frame height around the louvers"),
    ("louver_span", "frame_h / sin(louver_angle)", "mm", "Inclined side between frame faces"),
    ("louver_land", "louver_thk / sin(louver_angle)", "mm", "Horizontal blade end width"),
    ("louver_z0", "air_gap + phone_thk + roof_clear", "mm", "Lower frame face"),
    ("inner_len", "enc_len - 2 * wall", "mm", "Enclosure inner length"),
    ("inner_wid", "enc_wid - 2 * wall", "mm", "Enclosure inner width"),
    ("tray_len", "inner_len - 2 * side_fit", "mm", "Tray length"),
    ("tray_wid", "inner_wid - 2 * tray_clear", "mm", "Tray width"),
    ("rim_z", "32 mm", "mm", "Assembly reference height"),
    ("tray_z", "rim_z - lip_clear - lip_h - tray_thk", "mm", "Tray bottom height in the enclosure"),
    ("rail_z", "tray_z - rail_h", "mm", "Lower rail bottom height"),
    ("lip_z", "tray_z + tray_thk + lip_clear", "mm", "Upper lip bottom height"),
    ("phone_x", "(tray_len - phone_len) / 2", "mm", "Phone left edge on the tray"),
    ("phone_y", "(tray_wid - phone_wid) / 2", "mm", "Phone front edge on the tray"),
    ("floor_top", "rim_z - enc_hgt + wall", "mm", "Cavity floor top height"),
    ("cavity_h", "tray_z - floor_top", "mm", "Clear height from floor top to tray underside"),
    ("win_y0", "enc_wid / 2 - win_span / 2", "mm", "Cable window front edge"),
    ("win_z0", "floor_top + win_off - win_h / 2", "mm", "Cable window bottom height"),
    ("socket_x", "hook_x + 2 mm + tray_clear - side_fit - 0.22 mm", "mm", "Tray catch-socket left edge"),
    ("slit_y", "tray_wid + 1 mm - slit_len", "mm", "Open spring-slit front edge"),
    ("relief_y1", "rail_y1 - wall - tray_clear + travel", "mm", "Front rail-relief Y on the tray"),
    ("relief_y2", "rail_y2 - wall - tray_clear + travel", "mm", "Rear rail-relief Y on the tray"),
    ("vent_count", "floor((enc_len - 2 * vent_margin + vent_gap) / (vent_slot + vent_gap))", "", "Long-side vents per wall"),
    ("vent_pitch", "vent_slot + vent_gap", "mm", "Side vent pitch"),
    ("louver_plan", "louver_span * cos(louver_angle) + louver_land", "mm", "Louver plan width"),
    ("roof_len", "inner_len - 2 * tray_clear - 4 mm", "mm", "Roof outer length"),
    ("roof_wid", "tray_wid - 4 mm", "mm", "Roof outer width"),
    ("louver_count", "15", "", "Louver count"),
    ("louver_pitch", "(roof_len - 2 mm - louver_plan) / (louver_count - 1)", "mm", "Louver pitch"),
    ("louver_overlap", "louver_plan - louver_pitch", "mm", "Plan overlap of adjacent louvers"),
    ("foot_h", "air_gap + phone_thk + roof_clear", "mm", "Roof foot height, screen clearance included"),
    ("notch1_x", "enc_len / 2 - notch_gap / 2 - notch_w", "mm", "First rear notch left edge"),
    ("notch2_x", "enc_len / 2 + notch_gap / 2", "mm", "Second rear notch left edge"),
]

_handlers = []
_stage = "idle"


def cm(value_mm):
    return value_mm / 10.0


def point(x_mm, y_mm, z_mm=0.0):
    return adsk.core.Point3D.create(cm(x_mm), cm(y_mm), cm(z_mm))


def value(expression):
    return adsk.core.ValueInput.createByString(expression)


def collection(items):
    bag = adsk.core.ObjectCollection.create()
    for item in items:
        bag.add(item)
    return bag


def fail(message):
    raise RuntimeError("%s | stage=%s" % (message, _stage))


def set_stage(name):
    global _stage
    _stage = name


def require_healthy(feature, name):
    if feature is None:
        fail("Feature was not created: " + name)
    feature.name = name
    if feature.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
        fail("Unhealthy feature %s: %s" % (name, feature.errorOrWarningMessage))
    return feature


def require_sketch(sketch):
    if sketch is None:
        fail("Sketch was not created")
    if sketch.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
        fail("Unhealthy sketch %s: %s" % (sketch.name, sketch.errorOrWarningMessage))
    if not sketch.isFullyConstrained:
        fail("Sketch is not fully constrained: %s" % sketch.name)
    return sketch


def only_profile(sketch):
    if sketch.profiles.count != 1:
        fail("Sketch %s has %d profiles, expected 1" % (sketch.name, sketch.profiles.count))
    return sketch.profiles.item(0)


def largest_profile(sketch):
    best = None
    best_area = -1.0
    for index in range(sketch.profiles.count):
        profile = sketch.profiles.item(index)
        area = profile.areaProperties().area
        if area > best_area:
            best = profile
            best_area = area
    if best is None:
        fail("Sketch has no closed profile: " + sketch.name)
    return best


def text_point(first, second):
    a = first.geometry
    b = second.geometry
    return adsk.core.Point3D.create((a.x + b.x) / 2.0 + 0.25, (a.y + b.y) / 2.0 + 0.25, 0)


def dim_distance(sketch, first, second, orientation, expression):
    dimension = sketch.sketchDimensions.addDistanceDimension(
        first, second, orientation, text_point(first, second))
    if dimension is None:
        fail("Distance dimension failed: " + expression)
    dimension.parameter.expression = expression
    return dimension


def dim_radius(sketch, arc, expression):
    center = arc.centerSketchPoint.geometry
    text = adsk.core.Point3D.create(center.x + 0.4, center.y + 0.4, 0)
    dimension = sketch.sketchDimensions.addRadialDimension(arc, text)
    if dimension is None:
        fail("Radial dimension failed: " + expression)
    dimension.parameter.expression = expression
    return dimension


def dim_diameter(sketch, circle, expression):
    center = circle.centerSketchPoint.geometry
    text = adsk.core.Point3D.create(center.x + 0.5, center.y + 0.5, 0)
    dimension = sketch.sketchDimensions.addDiameterDimension(circle, text)
    if dimension is None:
        fail("Diameter dimension failed: " + expression)
    dimension.parameter.expression = expression
    return dimension


def dim_angle(sketch, line_a, line_b, expression, text):
    dimension = sketch.sketchDimensions.addAngularDimension(line_a, line_b, text)
    if dimension is None:
        fail("Angular dimension failed: " + expression)
    dimension.parameter.expression = expression
    return dimension


def join_points(sketch, first, second):
    if first != second:
        sketch.geometricConstraints.addCoincident(first, second)


def add_arc(sketch, center_pt, start_pt, sweep_deg):
    arc = sketch.sketchCurves.sketchArcs.addByCenterStartSweep(
        center_pt, start_pt, math.radians(sweep_deg))
    start_geom = start_pt.geometry
    if arc.startSketchPoint.geometry.distanceTo(start_geom) < arc.endSketchPoint.geometry.distanceTo(start_geom):
        near, far = arc.startSketchPoint, arc.endSketchPoint
    else:
        near, far = arc.endSketchPoint, arc.startSketchPoint
    join_points(sketch, near, start_pt)
    if isinstance(center_pt, adsk.fusion.SketchPoint):
        join_points(sketch, arc.centerSketchPoint, center_pt)
    return arc, far


def new_sketch(component, plane, name):
    sketch = component.sketches.add(plane)
    sketch.name = name
    return sketch


def sketch_xy(sketch, x_mm, y_mm, z_mm):
    mapped = sketch.modelToSketchSpace(point(x_mm, y_mm, z_mm))
    return mapped.x * 10.0, mapped.y * 10.0


def axis_delta(sketch, axis_name):
    origin = sketch.modelToSketchSpace(point(0, 0, 0))
    if axis_name == "x":
        moved = sketch.modelToSketchSpace(point(10, 0, 0))
    elif axis_name == "y":
        moved = sketch.modelToSketchSpace(point(0, 10, 0))
    else:
        moved = sketch.modelToSketchSpace(point(0, 0, 10))
    return (moved.x - origin.x) * 10.0, (moved.y - origin.y) * 10.0


def plane_axes(sketch):
    """Return the two model axes that move in this sketch, with sketch H/V mapping."""
    deltas = {}
    for axis in ("x", "y", "z"):
        dx, dy = axis_delta(sketch, axis)
        deltas[axis] = (dx, dy, math.hypot(dx, dy))
    moving = [axis for axis in ("x", "y", "z") if deltas[axis][2] > 1.0]
    if len(moving) != 2:
        fail("Sketch plane axis probe failed: %s" % sketch.name)
    horiz = None
    vert = None
    for axis in moving:
        dx, dy, _mag = deltas[axis]
        if abs(dx) >= abs(dy):
            horiz = (axis, 1.0 if dx >= 0 else -1.0)
        else:
            vert = (axis, 1.0 if dy >= 0 else -1.0)
    if horiz is None or vert is None:
        fail("Sketch H/V mapping failed: %s" % sketch.name)
    return horiz, vert, deltas


def locate_point(sketch, sketch_pt, model_xyz, expr_xyz):
    horiz, vert, _deltas = plane_axes(sketch)
    origin = sketch.originPoint
    mapped = sketch.modelToSketchSpace(point(*model_xyz))
    axis_h, sign_h = horiz
    axis_v, sign_v = vert
    coord = {"x": model_xyz[0], "y": model_xyz[1], "z": model_xyz[2]}
    expr = {"x": expr_xyz[0], "y": expr_xyz[1], "z": expr_xyz[2]}

    if abs(mapped.x) < TOL_CM and abs(mapped.y) < TOL_CM:
        sketch.geometricConstraints.addCoincident(sketch_pt, origin)
        return
    if abs(mapped.x) < TOL_CM:
        sketch.geometricConstraints.addVerticalPoints(origin, sketch_pt)
    else:
        dim_distance(sketch, origin, sketch_pt, HORIZONTAL, expr[axis_h] if sign_h > 0 else expr[axis_h])
    if abs(mapped.y) < TOL_CM:
        sketch.geometricConstraints.addHorizontalPoints(origin, sketch_pt)
    else:
        dim_distance(sketch, origin, sketch_pt, VERTICAL, ("abs("+expr[axis_v]+")") if coord[axis_v] < 0 else expr[axis_v])
    # Keep unused locals quiet for static readers; values document the probe.
    _ = coord


def constrain_hv_line(sketch, line, start_xyz, end_xyz):
    sx, sy = sketch_xy(sketch, *start_xyz)
    ex, ey = sketch_xy(sketch, *end_xyz)
    if abs(sy - ey) <= abs(sx - ex):
        sketch.geometricConstraints.addHorizontal(line)
    else:
        sketch.geometricConstraints.addVertical(line)


def add_model_rectangle(sketch, corners, exprs, locate_expr):
    """Axis-aligned rectangle from four model corners, fully constrained to origin."""
    lines = sketch.sketchCurves.sketchLines
    pts = [point(*corner) for corner in corners]
    sketch_pts = [sketch.modelToSketchSpace(pt) for pt in pts]
    first = lines.addByTwoPoints(sketch_pts[0], sketch_pts[1])
    second = lines.addByTwoPoints(first.endSketchPoint, sketch_pts[2])
    third = lines.addByTwoPoints(second.endSketchPoint, sketch_pts[3])
    fourth = lines.addByTwoPoints(third.endSketchPoint, first.startSketchPoint)
    edges = (first, second, third, fourth)
    for index, line in enumerate(edges):
        constrain_hv_line(sketch, line, corners[index], corners[(index + 1) % 4])
    locate_point(sketch, first.startSketchPoint, corners[0], locate_expr)
    horiz, vert, _deltas = plane_axes(sketch)
    # Size from the located corner to the opposite corner.
    opposite = second.endSketchPoint
    axis_h = horiz[0]
    axis_v = vert[0]
    expr = {"x": exprs[0], "y": exprs[1], "z": exprs[2]}
    mapped_opp = sketch.modelToSketchSpace(point(*corners[2]))
    if abs(mapped_opp.x) >= TOL_CM:
        dim_distance(sketch, sketch.originPoint, opposite, HORIZONTAL, expr[axis_h])
    if abs(mapped_opp.y) >= TOL_CM:
        dim_distance(sketch, sketch.originPoint, opposite, VERTICAL, expr[axis_v])
    return edges


def xy_rect(sketch, x0, y0, x1, y1, z, x0e, y0e, x1e, y1e):
    corners = ((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))
    add_model_rectangle(sketch, corners, (x1e, y1e, None), (x0e, y0e, None))


def xz_rect(sketch, x0, z0, x1, z1, y, x0e, z0e, x1e, z1e):
    corners = ((x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1))
    add_model_rectangle(sketch, corners, (x1e, None, z1e), (x0e, None, z0e))


def yz_rect(sketch, y0, z0, y1, z1, x, y0e, z0e, y1e, z1e):
    corners = ((x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1))
    add_model_rectangle(sketch, corners, (None, y1e, z1e), (None, y0e, z0e))


def rounded_rect_xy(sketch, x0, y0, x1, y1, radius, z, x0e, y0e, x1e, y1e, rexp):
    """Rounded rectangle on an XY-parallel sketch, fully constrained."""
    lines = sketch.sketchCurves.sketchLines
    constraints = sketch.geometricConstraints
    r = radius

    def sp(x, y):
        return sketch.modelToSketchSpace(point(x, y, z))

    bottom = lines.addByTwoPoints(sp(x0 + r, y0), sp(x1 - r, y0))
    arc_br, end = add_arc(sketch, sp(x1 - r, y0 + r), bottom.endSketchPoint, 90)
    right = lines.addByTwoPoints(end, sp(x1, y1 - r))
    arc_tr, end = add_arc(sketch, sp(x1 - r, y1 - r), right.endSketchPoint, 90)
    top = lines.addByTwoPoints(end, sp(x0 + r, y1))
    arc_tl, end = add_arc(sketch, sp(x0 + r, y1 - r), top.endSketchPoint, 90)
    left = lines.addByTwoPoints(end, sp(x0, y0 + r))
    arc_bl, end = add_arc(sketch, sp(x0 + r, y0 + r), left.endSketchPoint, 90)
    join_points(sketch, end, bottom.startSketchPoint)

    constraints.addHorizontal(bottom)
    constraints.addHorizontal(top)
    constraints.addVertical(left)
    constraints.addVertical(right)
    for line_a, arc, line_b in (
        (bottom, arc_br, right),
        (right, arc_tr, top),
        (top, arc_tl, left),
        (left, arc_bl, bottom),
    ):
        constraints.addTangent(line_a, arc)
        constraints.addTangent(arc, line_b)
    constraints.addEqual(arc_br, arc_tr)
    constraints.addEqual(arc_br, arc_tl)
    constraints.addEqual(arc_br, arc_bl)
    dim_radius(sketch, arc_br, rexp)

    origin = sketch.originPoint
    left_pt = left.startSketchPoint
    right_pt = right.startSketchPoint
    bottom_pt = bottom.startSketchPoint
    top_pt = top.startSketchPoint
    left_xy = sketch_xy(sketch, x0, y0 + r, z)
    right_xy = sketch_xy(sketch, x1, y0 + r, z)
    bottom_xy = sketch_xy(sketch, x0 + r, y0, z)
    top_xy = sketch_xy(sketch, x0 + r, y1, z)

    if abs(left_xy[0]) < 1e-6:
        constraints.addVerticalPoints(origin, left_pt)
    else:
        dim_distance(sketch, origin, left_pt, HORIZONTAL, x0e)
    if abs(right_xy[0]) < 1e-6:
        constraints.addVerticalPoints(origin, right_pt)
    else:
        dim_distance(sketch, origin, right_pt, HORIZONTAL, x1e)
    if abs(bottom_xy[1]) < 1e-6:
        constraints.addHorizontalPoints(origin, bottom_pt)
    else:
        dim_distance(sketch, origin, bottom_pt, VERTICAL, y0e)
    if abs(top_xy[1]) < 1e-6:
        constraints.addHorizontalPoints(origin, top_pt)
    else:
        dim_distance(sketch, origin, top_pt, VERTICAL, y1e)


def circle_xy(sketch, cx, cy, z, radius_mm, cxe, cye, dexp):
    center = sketch.modelToSketchSpace(point(cx, cy, z))
    circle = sketch.sketchCurves.sketchCircles.addByCenterRadius(center, cm(radius_mm))
    locate_point(sketch, circle.centerSketchPoint, (cx, cy, z), (cxe, cye, None))
    dim_diameter(sketch, circle, dexp)
    return circle


def offset_plane(component, base, expression, name):
    planes = component.constructionPlanes
    plane_input = planes.createInput()
    plane_input.setByOffset(base, value(expression))
    plane = planes.add(plane_input)
    plane.name = name
    return plane


def offset_plane_to(component, base, expression, name, axis, target_mm):
    plane = offset_plane(component, base, expression, name)
    origin = plane.geometry.origin
    actual = {"x": origin.x, "y": origin.y, "z": origin.z}[axis]
    if abs(actual - cm(target_mm)) > TOL_CM:
        plane.definition.offset.expression = "-(%s)" % expression
        origin = plane.geometry.origin
        actual = {"x": origin.x, "y": origin.y, "z": origin.z}[axis]
    if abs(actual - cm(target_mm)) > TOL_CM:
        fail("Plane %s is not at %s=%s mm" % (name, axis, target_mm))
    return plane


def extent_negative(plane, axis, want_positive):
    normal = plane.geometry.normal
    component = {"x": normal.x, "y": normal.y, "z": normal.z}[axis]
    if abs(component) < 0.5:
        fail("Plane normal is not aligned with %s" % axis)
    going_positive = component > 0
    return going_positive != bool(want_positive)


def extrude(component, profile, distance_expr, operation, name, participants=None,
            start_expr=None, negative=False):
    features = component.features.extrudeFeatures
    extrude_input = features.createInput(collection([profile]), operation)
    if start_expr is not None:
        extrude_input.startExtent = adsk.fusion.OffsetStartDefinition.create(value(start_expr))
    direction = (
        adsk.fusion.ExtentDirections.NegativeExtentDirection
        if negative else
        adsk.fusion.ExtentDirections.PositiveExtentDirection
    )
    extrude_input.setOneSideExtent(
        adsk.fusion.DistanceExtentDefinition.create(value(distance_expr)),
        direction,
    )
    if participants is not None:
        extrude_input.participantBodies = participants
    return require_healthy(features.add(extrude_input), name)


def pattern_feature(component, feature, axis, quantity_expr, distance_expr, name):
    patterns = component.features.rectangularPatternFeatures
    pattern_input = patterns.createInput(
        collection([feature]),
        axis,
        value(quantity_expr),
        value(distance_expr),
        adsk.fusion.PatternDistanceType.SpacingPatternDistanceType,
    )
    return require_healthy(patterns.add(pattern_input), name)


def first_body(component, name):
    if component.bRepBodies.count != 1:
        fail("%s body count is %d, expected 1" % (name, component.bRepBodies.count))
    body = component.bRepBodies.item(0)
    if not body.isSolid:
        fail("%s body is not solid" % name)
    body.name = name
    return body


def create_user_parameters(design):
    for name, expression, unit, comment in USER_PARAMETERS:
        set_stage(name)
        design.userParameters.add(name, value(expression), unit, comment)


def read_parameter_values(design):
    values = {}
    for name, _expression, unit, _comment in USER_PARAMETERS:
        raw = design.userParameters.itemByName(name).value
        if unit == "mm":
            values[name] = raw * 10.0
        elif unit == "deg":
            values[name] = raw * 180.0 / math.pi
        else:
            values[name] = raw
    return values


def self_check_values(v):
    errors = []
    if v["wall"] < 2.0:
        errors.append("wall must stay at least 2 mm")
    if v["louver_thk"] < 2.0:
        errors.append("louver_thk must stay at least 2 mm")
    if v["inner_r"] < 1.0:
        errors.append("inner corner radius is too small")
    if abs(v["phone_x"] - (v["tray_len"] - v["phone_len"]) / 2.0) > 0.02:
        errors.append("phone is not centered on the tray length")
    if abs(v["phone_y"] - (v["tray_wid"] - v["phone_wid"]) / 2.0) > 0.02:
        errors.append("phone is not centered on the tray width")
    if abs(v["rim_z"] - 32.0) > 0.01:
        errors.append("rim datum must stay at 32 mm when depth changes")
    if v["cavity_h"] < 29.98:
        errors.append("lower cable compartment is under 30 mm")
    if abs(v["enc_hgt"] - 38.15) <= 0.02 and abs(v["cavity_h"] - 30.0) > 0.02:
        errors.append("baseline floor top to tray underside must be exactly 30 mm")
    win_y1 = v["win_y0"] + v["win_span"]
    win_z1 = v["win_z0"] + v["win_h"]
    phone_usb_y = v["wall"] + v["tray_clear"] + v["phone_y"] + v["phone_wid"] / 2.0
    if abs((v["win_y0"] + win_y1) / 2.0 - phone_usb_y) > 0.05:
        errors.append("cable window is not centered on the phone USB")
    if abs((v["win_z0"] + win_z1) / 2.0 - (v["floor_top"] + v["win_off"])) > 0.05:
        errors.append("cable window is not centered 15 mm above the floor top")
    plug_fits = (
        (v["win_span"] + 0.01 >= v["plug_wid"] and v["win_h"] + 0.01 >= v["plug_thk"])
        or (v["win_span"] + 0.01 >= v["plug_thk"] and v["win_h"] + 0.01 >= v["plug_wid"])
    )
    if not plug_fits:
        errors.append("cable window cannot thread a 13 x 10 mm plug")
    if v["win_z0"] < v["floor_top"] + 1.0:
        errors.append("cable window is too close to the floor")
    if win_z1 > v["rail_z"] - 0.4:
        errors.append("cable window collides with the slide rails")
    if v["win_y0"] < v["corner_r"] or win_y1 > v["enc_wid"] - v["corner_r"]:
        errors.append("cable window collides with a side-wall corner")
    if v["foot_x"] < 3.0 or v["foot_y"] + 0.01 < v["frame_t"]:
        errors.append("roof feet must overlap the frame bars")
    hook_tray = v["hook_x"] + 2.0
    hook_tray_end = hook_tray + v["hook_w"]
    grip_x0 = v["enc_len"] / 2.0 - 16.0
    grip_x1 = v["enc_len"] / 2.0 + 16.0
    tray_ox = v["wall"] + v["tray_clear"]
    if hook_tray_end + tray_ox > grip_x0 - 0.4 and hook_tray + tray_ox < grip_x1 + 0.4:
        errors.append("front roof catch overlaps the grip")
    if hook_tray < v["phone_x"] + 0.4:
        errors.append("roof catches collide with the left clips")
    if hook_tray_end > v["phone_x"] + v["phone_len"] - 0.4:
        errors.append("roof catches collide with the right clips")
    overlap=v["hook_sock_y0"]-v["hook_toe_y0"]
    travel_limit=v["hook_sock_y0"]+v["hook_sock_d"]-v["hook_beam_y0"]-v["hook_beam_d"]
    if not 0.3 <= overlap < v["hook_press"] < travel_limit:
        errors.append("Roof latch travel unavailable")
    if min(v["hook_beam_d"],v["hook_sock_y0"],v["louver_thk"],
           v["slit_x"]-1.5,v["wall"]) < 1.599:
        errors.append("Thin section below 1.6 mm at beam, socket, slat, spring or wall")
    if v["lip_proj"]<=v["tray_clear"]+0.75 or v["lip_h"]-v["lip_proj"]+0.75<1.19:
        errors.append("Upper rail edge too thin")
    front_toe_y1 = v["hook_toe_y0"] + v["hook_toe_d"]
    rear_toe_y0 = v["tray_wid"] - v["hook_toe_y0"] - v["hook_toe_d"]
    if front_toe_y1 + v["hook_press"] >= v["phone_y"] - 0.05:
        errors.append("compressed front catch hits the phone")
    if rear_toe_y0 - v["hook_press"] <= v["phone_y"] + v["phone_wid"] + 0.05:
        errors.append("compressed rear catch hits the phone")
    if v["hook_sock_y0"] + v["hook_sock_d"] >= v["phone_y"] - 0.05:
        errors.append("front catch socket hits the phone")
    if v["tray_wid"] - v["hook_sock_y0"] - v["hook_sock_d"] <= v["phone_y"] + v["phone_wid"] + 0.05:
        errors.append("rear catch socket hits the phone")
    clip_y0 = v["phone_y"] + 10.0
    clip_y1 = clip_y0 + 7.0
    if v["hook_sock_y0"] < clip_y1 and v["hook_sock_y0"] + v["hook_sock_d"] > clip_y0:
        errors.append("catch sockets sit on the phone clips")
    rear_sock_y0 = v["tray_wid"] - v["hook_sock_y0"] - v["hook_sock_d"]
    if rear_sock_y0 < clip_y1 and rear_sock_y0 + v["hook_sock_d"] > clip_y0:
        errors.append("rear catch sockets sit on the phone clips")
    foot_front_y1 = 2.0 + v["foot_y"]
    foot_rear_y0 = 2.0 + v["roof_wid"] - v["foot_y"]
    for foot_x0 in (2.0, 2.0 + v["roof_len"] - v["foot_x"]):
        foot_x1 = foot_x0 + v["foot_x"]
        if hook_tray < foot_x1 + 0.4 and hook_tray_end > foot_x0 - 0.4:
            if v["hook_toe_y0"] < foot_front_y1 and front_toe_y1 > 2.0:
                errors.append("front roof catch collides with a roof foot")
            if rear_toe_y0 < 2.0 + v["roof_wid"] and rear_toe_y0 + v["hook_toe_d"] > foot_rear_y0:
                errors.append("rear roof catch collides with a roof foot")
    slit_y1 = v["slit_y"] + v["slit_len"]
    if slit_y1 < v["tray_wid"]:
        errors.append("Spring slit must open at the back")
    if v["slit_y"] > v["tray_wid"] - v["detent_inset"] or slit_y1 < v["tray_wid"] - v["detent_inset"]:
        errors.append("spring slit does not cover the detent")
    relief_span = v["rail_len"] + 1.0
    for relief_y in (v["relief_y1"], v["relief_y2"]):
        relief_y0 = relief_y - 0.5
        if relief_y0 < slit_y1 and relief_y0 + relief_span > v["slit_y"]:
            errors.append("rail relief crosses a spring slit")
        if relief_y0 < v["hook_sock_y0"] + v["hook_sock_d"] and relief_y0 + relief_span > v["hook_sock_y0"]:
            errors.append("rail relief crosses a catch socket")
        if relief_y0 < rear_sock_y0 + v["hook_sock_d"] and relief_y0 + relief_span > rear_sock_y0:
            errors.append("rail relief crosses a rear catch socket")
    if v["socket_x"] < 4.0 or v["socket_x"] + v["hook_w"] + 0.8 > v["tray_len"] - 4.0:
        errors.append("catch sockets sit too close to the tray ends")
    if v["roof_clear"] < 12.0:
        errors.append("roof_clear must be at least 12 mm")
    if v["air_gap"] < 5.0:
        errors.append("air_gap must stay at least 5 mm")
    if abs(v["louver_angle"] - 45.0) > 0.01:
        errors.append("baseline louvers are specified at 45 deg")
    gap = v["louver_pitch"] * math.sin(math.radians(v["louver_angle"])) - v["louver_thk"]
    if gap < 1.6:
        errors.append("louver airflow gap is under 1.6 mm")
    if v["louver_overlap"] < 2.0:
        errors.append("louver plan overlap must be at least 2 mm")
    if v["vent_count"] < 2:
        errors.append("vent_count must be at least 2")
    vent_end = v["vent_margin"] + v["vent_count"] * v["vent_slot"] + (v["vent_count"] - 1) * v["vent_gap"]
    if vent_end > v["enc_len"] - v["vent_margin"] + 0.05:
        errors.append("vent row exceeds the side-wall margin")
    if v["vent_z"] < v["floor_top"] + 2.0:
        errors.append("side vents sit too close to the floor")
    if v["vent_z"] + v["vent_h"] > v["tray_z"] - 13.0 - 2.4:
        errors.append("Keep at least 2.4 mm between vents and finger recess")
    if v["tray_z"] - 13.0 < v["floor_top"] + 2.0:
        errors.append("thumb recess cuts too close to the floor")
    if grip_x0 < v["corner_r"] + 2.0 or grip_x1 > v["enc_len"] - v["corner_r"] - 2.0:
        errors.append("thumb recess collides with a front corner")
    if v["louver_count"] < 4:
        errors.append("louver_count must be at least 4")
    last_end = 1.0 + v["louver_plan"] + (v["louver_count"] - 1) * v["louver_pitch"]
    if last_end < v["roof_len"] - v["frame_t"] + 1.0:
        errors.append("last louver does not overlap the right roof bar")
    if last_end > v["roof_len"] - 0.4:
        errors.append("last louver extends past the roof")
    if abs(v["louver_z0"]-v["foot_h"]) > 0.001 or abs(v["louver_span"]*math.sin(math.radians(v["louver_angle"]))-v["frame_h"]) > 0.001:
        errors.append("Both blade ends must be flush with the frame")
    if v["lip_z"] + v["lip_h"] > v["rim_z"] + 0.05:
        errors.append("upper lip exceeds enclosure height")
    if v["notch1_x"] < v["wall"] + 4.0:
        errors.append("rear notches collide with the side walls")
    if v["notch2_x"] + v["notch_w"] > v["enc_len"] - v["wall"] - 4.0:
        errors.append("rear notches collide with the side walls")
    if not 10 <= v["travel"] <= 12 or v["travel"] <= v["rail_len"]+1:
        errors.append("Travel must clear upper lips")
    if v["notch_h"]-v["rim_z"]+v["tray_z"] < 8:
        errors.append("Cable passage is too tight")
    if not 0.1 <= v["side_fit"] <= v["tray_clear"] or v["lip_clear"]-v["runner_h"] < 0.10:
        errors.append("Running clearance too small")
    if not 0 < v["clip_preload"] < 0.4 or not 0 < v["usb_end_thk"] <= v["phone_thk"]:
        errors.append("Invalid Pixel thickness or spring deflection")
    if errors:
        fail("Self-check failed: " + "; ".join(errors))
    return {
        "blade_contact_mm": round(v["louver_land"],3),
        "louver_air_gap_mm": round(gap, 3),
        "enc_mm": [v["enc_len"], v["enc_wid"], v["enc_hgt"]],
        "tray_mm": [round(v["tray_len"], 3), round(v["tray_wid"], 3)],
        "cavity_h_mm": round(v["cavity_h"], 3),
        "phone_inset_mm": [round(v["phone_x"], 3), round(v["phone_y"], 3)],
        "window_mm": [v["win_span"], v["win_h"]],
        "window_y0_mm": round(v["win_y0"], 3),
        "window_z0_mm": round(v["win_z0"], 3),
        "hook_x_mm": round(v["hook_x"], 3),
        "louver_count": v["louver_count"],
        "louver_overlap_mm": round(v["louver_overlap"], 3),
        "vent_count": v["vent_count"],
        "slit_y_mm": round(v["slit_y"], 3),
    }


def add_component(root, name, x_mm, y_mm, z_mm):
    transform = adsk.core.Matrix3D.create()
    transform.translation = adsk.core.Vector3D.create(cm(x_mm), cm(y_mm), cm(z_mm))
    occurrence = root.occurrences.addNewComponent(transform)
    occurrence.component.name = name
    return occurrence


def target_edges(body, name, targets, vertical=False):
    set_stage(name)
    edges = []
    for edge in body.edges:
        bounds = edge.boundingBox
        center = tuple(5*(a+b) for a,b in zip(bounds.minPoint.asArray(),bounds.maxPoint.asArray()))
        if vertical:
            lo,hi=bounds.minPoint.z*10,bounds.maxPoint.z*10
            if edge.geometry.curveType == adsk.core.Curve3DTypes.Line3DCurveType and any(
                    math.dist(center[:2],t[:2])<0.01 and lo<t[2]<hi for t in targets):
                edges.append(edge)
        elif any(math.dist(center,target)<0.01 for target in targets):
            edges.append(edge)
    if len(edges)!=len(targets):
        fail(f"Expected {len(targets)} edges, found {len(edges)}")
    return collection(edges)


def round_contacts(component,body,name,targets,radius,vertical=False):
    edges=target_edges(body,name,targets,vertical)
    features=component.features.filletFeatures
    spec=features.createInput()
    spec.edgeSetInputs.addConstantRadiusEdgeSet(edges,value(radius),vertical)
    require_healthy(features.add(spec),name)


def bevel(component, body, name, targets, depth):
    edges=target_edges(body,name,targets)
    features=component.features.chamferFeatures
    spec=features.createInput2()
    spec.chamferEdgeSets.addEqualDistanceChamferEdgeSet(edges,value(depth),False)
    require_healthy(features.add(spec),name)


def build_enclosure(component, v):
    set_stage("enclosure.outer")
    sketch = new_sketch(component, component.xYConstructionPlane, "Enc outer")
    rounded_rect_xy(
        sketch, 0.0, 0.0, v["enc_len"], v["enc_wid"], v["corner_r"], 0.0,
        "0 mm", "0 mm", "enc_len", "enc_wid", "corner_r")
    require_sketch(sketch)
    extrude(component, only_profile(sketch), "enc_hgt", NEW_BODY, "Enc outer solid", start_expr="rim_z - enc_hgt")
    body = first_body(component, "Enclosure")

    set_stage("enclosure.cavity")
    cavity = new_sketch(component, component.xYConstructionPlane, "Enc cavity")
    rounded_rect_xy(
        cavity, v["wall"], v["wall"], v["enc_len"] - v["wall"], v["enc_wid"] - v["wall"],
        v["inner_r"], 0.0, "wall", "wall", "enc_len - wall", "enc_wid - wall", "inner_r")
    require_sketch(cavity)
    extrude(
        component, only_profile(cavity), "enc_hgt - wall + 1 mm", CUT, "Enc cavity cut",
        participants=[body], start_expr="rim_z - enc_hgt + wall")
    body = first_body(component, "Enclosure")

    set_stage("enclosure.front_opening")
    front = new_sketch(component, component.xZConstructionPlane, "Enc front opening")
    xz_rect(
        front,
        v["wall"] - 0.1, v["tray_z"]-v["lip_clear"],
        v["enc_len"] - v["wall"] + 0.1, v["rim_z"] + 0.2,
        0.0,
        "wall - 0.1 mm", "tray_z - lip_clear",
        "enc_len - wall + 0.1 mm", "rim_z + 0.2 mm")
    require_sketch(front)
    extrude(
        component, only_profile(front), "corner_r + 1 mm", CUT, "Enc front opening cut",
        participants=[body],
        negative=extent_negative(component.xZConstructionPlane, "y", True))
    body = first_body(component, "Enclosure")

    set_stage("enclosure.rear_notches")
    rear_plane = offset_plane_to(
        component, component.xZConstructionPlane, "enc_wid", "Enc rear plane", "y", v["enc_wid"])
    for index, (x_mm, x_expr) in enumerate(
        ((v["notch1_x"], "notch1_x"), (v["notch2_x"], "notch2_x")), start=1
    ):
        notch = new_sketch(component, rear_plane, "Enc rear notch %d" % index)
        xz_rect(
            notch, x_mm, v["rim_z"] - v["notch_h"], x_mm + v["notch_w"], v["rim_z"] + 0.2,
            v["enc_wid"], x_expr, "rim_z - notch_h", "%s + notch_w" % x_expr, "rim_z + 0.2 mm")
        require_sketch(notch)
        extrude(
            component, only_profile(notch), "wall + 1 mm", CUT, "Enc rear notch cut %d" % index,
            participants=[body],
            negative=extent_negative(rear_plane, "y", False))
        body = first_body(component, "Enclosure")

    set_stage("enclosure.vents")
    front = new_sketch(component, component.xZConstructionPlane, "Enc front vent")
    xz_rect(
        front, v["vent_margin"], v["vent_z"], v["vent_margin"] + v["vent_slot"], v["vent_z"] + v["vent_h"],
        0.0, "vent_margin", "vent_z", "vent_margin + vent_slot", "vent_z + vent_h")
    require_sketch(front)
    front_cut = extrude(
        component, only_profile(front), "wall + 1 mm", CUT, "Enc front vent cut",
        participants=[body],
        negative=extent_negative(component.xZConstructionPlane, "y", True))
    if v["vent_count"] > 1:
        pattern_feature(component, front_cut, component.xConstructionAxis, "vent_count", "vent_pitch", "Enc front vent row")
    body = first_body(component, "Enclosure")

    rear_vent_plane = offset_plane_to(
        component, component.xZConstructionPlane, "enc_wid", "Enc rear vent plane", "y", v["enc_wid"])
    rear_vent = new_sketch(component, rear_vent_plane, "Enc rear vent")
    xz_rect(
        rear_vent, v["vent_margin"], v["vent_z"], v["vent_margin"] + v["vent_slot"], v["vent_z"] + v["vent_h"],
        v["enc_wid"], "vent_margin", "vent_z", "vent_margin + vent_slot", "vent_z + vent_h")
    require_sketch(rear_vent)
    rear_cut = extrude(
        component, only_profile(rear_vent), "wall + 1 mm", CUT, "Enc rear vent cut",
        participants=[body],
        negative=extent_negative(rear_vent_plane, "y", False))
    if v["vent_count"] > 1:
        pattern_feature(component, rear_cut, component.xConstructionAxis, "vent_count", "vent_pitch", "Enc rear vent row")
    body = first_body(component, "Enclosure")

    set_stage("enclosure.cable_window")
    right_plane = offset_plane_to(
        component, component.yZConstructionPlane, "enc_len", "Enc right plane", "x", v["enc_len"])
    window = new_sketch(component, right_plane, "Enc cable window")
    yz_rect(
        window, v["win_y0"], v["win_z0"], v["win_y0"] + v["win_span"], v["win_z0"] + v["win_h"],
        v["enc_len"], "win_y0", "win_z0", "win_y0 + win_span", "win_z0 + win_h")
    require_sketch(window)
    extrude(
        component, only_profile(window), "wall + 1 mm", CUT, "Enc cable window cut",
        participants=[body],
        negative=extent_negative(right_plane, "x", False))
    body = first_body(component, "Enclosure")

    set_stage("enclosure.rails")
    grip=new_sketch(component,component.xZConstructionPlane,"Finger recess")
    xz_rect(grip,v["enc_len"]/2-16,v["tray_z"]-13,v["enc_len"]/2+16,v["rim_z"]+1,0,
            "enc_len/2-16 mm","tray_z-13 mm","enc_len/2+16 mm","rim_z+1 mm")
    require_sketch(grip)
    extrude(component,only_profile(grip),"wall+1 mm",CUT,"Grip opening",participants=[body],
            negative=extent_negative(component.xZConstructionPlane,"y",True))
    for side,x in [('L','wall'),('R','enc_len-wall-rail_proj')]:
        for y in ('rail_y1','rail_y2'):
            for z,h in [('rail_z','rail_h'),('lip_z','lip_h')]:
                proj='lip_proj' if z=='lip_z' else 'rail_proj'
                block(component,body,side+z+y,'wall' if side=='L' else 'enc_len-wall-'+proj,y,proj,'rail_len',z,h)
        block(component,body,side+" rear support",x,"rail_y3","rail_proj","rail_len","rail_z","rail_h")
        sk=new_sketch(component,component.xYConstructionPlane,"Round latch "+side)
        cx="wall-0.8 mm" if side=='L' else 'enc_len-wall+0.8 mm'
        cy="enc_wid-wall-tray_clear-detent_inset"
        circle_xy(sk,mm(component,cx),mm(component,cy),0,1.6,cx,cy,"2*(0.8 mm + tray_clear + snap_h)")
        require_sketch(sk)
        extrude(component,only_profile(sk),"tray_thk",JOIN,"Side detent "+side,participants=[body],start_expr="tray_z")
    bevel(component,body,"Cable entry shoulders",
          [(v["enc_len"]-v["wall"]/2,v["win_y0"]+off,v["win_z0"]+v["win_h"])
           for off in (0,v["win_span"])],"3 mm")
    bevel(component,body,"Lower guide gussets",
          [(x,v[k]+v["rail_len"]/2,v["rail_z"])
           for x in (v["wall"],v["enc_len"]-v["wall"])
           for k in ("rail_y1","rail_y2","rail_y3")],"rail_proj - 0.2 mm")
    inset=v["wall"]+v["lip_proj"]
    bevel(component,body,"Upper guide lead ins",
          [(x,v[k]+v["rail_len"]/2,v["lip_z"])
           for x in (inset,v["enc_len"]-inset)
           for k in ("rail_y1","rail_y2")],"lip_proj - 0.75 mm")
    return body


def mm(component, expr):
    return 10*component.parentDesign.unitsManager.evaluateExpression(expr,"mm")


def block(component,body,name,x,y,w,d,z,h,op=JOIN):
    sk=new_sketch(component,component.xYConstructionPlane,name)
    bounds=(x,y,"("+x+")+"+w,"("+y+")+"+d)
    xy_rect(sk,*(mm(component,e) for e in bounds),0,*bounds)
    require_sketch(sk)
    extrude(component,only_profile(sk),h,op,name+" feature",participants=[body],start_expr=z)


def build_tray(component, v):
    set_stage("tray.plate")
    sketch = new_sketch(component, component.xYConstructionPlane, "Tray plate")
    rounded_rect_xy(
        sketch, 0.0, 0.0, v["tray_len"], v["tray_wid"], 3.6, 0.0,
        "0 mm", "0 mm", "tray_len", "tray_wid", "inner_r")
    require_sketch(sketch)
    extrude(component, only_profile(sketch), "tray_thk", NEW_BODY, "Tray plate solid")
    body = first_body(component, "Tray")

    set_stage("tray.snap_dimple")
    seats, leads, noses, sides = [], [], [], []
    for left in (True,False):
        tag=" left" if left else " right"
        dimple=new_sketch(component,component.xYConstructionPlane,"Catch"+tag)
        x="0 mm" if left else "tray_len"
        circle_xy(dimple,mm(component,x),v["tray_wid"]-v["detent_inset"],0,v["catch_r"],x,"tray_wid - detent_inset","2*catch_r")
        require_sketch(dimple)
        extrude(component,only_profile(dimple),"tray_thk",CUT,"Catch"+tag,participants=[body])
        block(component,body,"Flex slit"+tag,"slit_x" if left else "tray_len-slit_x-slit_w",
              "slit_y","slit_w","slit_len","0 mm","tray_thk",CUT)
        for pos, ye in (("rail_y1", "relief_y1"), ("rail_y2", "relief_y2")):
            block(component,body,"Release"+tag+pos,"0 mm" if left else "tray_len-3 mm",
                  ye+"-0.5 mm","3 mm" if left else "4 mm","rail_len+1 mm","0 mm","tray_thk",CUT)
            if pos=="rail_y1":
                block(component,body,"Travel stop"+tag,"0.3 mm" if left else "tray_len-3.3 mm",
                      ye+"+rail_len+0.5 mm","3 mm","3 mm","tray_thk","lip_h")
            block(component,body,"Runner"+tag+pos,"0 mm" if left else "tray_len-1.6 mm",
                  ye+"-travel-0.5 mm","1.6 mm","travel-0.5 mm","tray_thk","runner_h")
        # Opposing pairs grip the short ends so neither long edge can rock free.
        wall="phone_x-clip_gap" if left else "phone_x+phone_len+clip_gap"
        x=wall+"-1.6 mm" if left else wall
        height="air_gap+"+("phone_thk" if left else "usb_end_thk")+"+1 mm-clip_gap-clip_preload"
        for label,y in [(" near","phone_y+10 mm"),(" far","phone_y+phone_wid-17 mm")]:
            block(component,body,"Flex arm"+tag+label,x,y,"1.6 mm","7 mm","tray_thk",height)
            block(component,body,"Snap"+tag+label,x if left else x+"-1 mm",y,
                  "2.6 mm","7 mm","tray_thk+"+height,"2.4 mm")
            wx,cy,hz=mm(component,wall),mm(component,y)+3.5,mm(component,"tray_thk+"+height)
            seats.append((wx,cy,hz))
            tip=wx+(1 if left else -1)
            leads.append((tip,cy,hz+2.4))
            noses.extend([(tip,cy,hz),(tip,cy,hz+1.3)])
            sides.extend((tip,cy+d,hz+0.7) for d in (-3.5,3.5))
    bevel(component,body,"Four snap seat ramps",seats,"1 mm")
    bevel(component,body,"Four snap entry ramps",leads,"1.1 mm")
    # Compliant pads near the USB end take up transverse play, clear of the central keys.
    for side,y in [("Front","phone_y-2 mm"),("Rear","phone_y+phone_wid+0.4 mm")]:
        block(component,body,side+" centering spring","phone_x+phone_len-25 mm",y,
              "7 mm","1.6 mm","tray_thk","air_gap+5 mm")
        block(component,body,side+" contact","phone_x+phone_len-25 mm",
              y if side=="Front" else y+"-0.55 mm","7 mm","2.15 mm","tray_thk+air_gap+3 mm","2 mm")
    bevel(component,body,"Centering leads",
          [(v["phone_x"]+v["phone_len"]-21.5,y,v["tray_thk"]+v["air_gap"]+5)
           for y in (v["phone_y"]+0.15,v["phone_y"]+v["phone_wid"]-0.15)],"0.75 mm")
    for y in (v["phone_y"]+0.15,v["phone_y"]+v["phone_wid"]-0.15):
        cx=v["phone_x"]+v["phone_len"]-21.5
        z=v["tray_thk"]+v["air_gap"]+3
        noses.extend([(cx,y,z),(cx,y,z+1.25)])
        sides.extend((cx+d,y,z+0.7) for d in (-3.5,3.5))
    round_contacts(component,body,"Rounded contact noses",noses,"0.45 mm")
    round_contacts(component,body,"Rounded contact sides",sides,"0.3 mm",True)
    for y, ye, d, de in (
        ("hook_sock_y0", "hook_sock_y0", "hook_sock_d", "hook_sock_d"),
        ("tray_wid-hook_sock_y0-hook_sock_d", "tray_wid - hook_sock_y0 - hook_sock_d",
         "hook_sock_d", "hook_sock_d"),
    ):
        block(component,body,"Roof socket "+y,"socket_x",ye,"hook_w+0.44 mm",d,"0 mm","tray_thk",CUT)
    rims=[]
    for x,xe in [(v["phone_x"]+9,"phone_x+9 mm"),(v["phone_x"]+v["phone_len"]-9,"phone_x+phone_len-9 mm")]:
        for y,ye in [(v["phone_y"]+9,"phone_y+9 mm"),(v["phone_y"]+v["phone_wid"]-9,"phone_y+phone_wid-9 mm")]:
            rims.append((x,y,v["tray_thk"]+v["air_gap"]))
            pad=new_sketch(component,component.xYConstructionPlane,"Phone support")
            circle_xy(pad,x,y,0,4,xe,ye,"8 mm")
            require_sketch(pad)
            extrude(component,only_profile(pad),"air_gap",JOIN,"Raised pad",participants=[body],start_expr="tray_thk")
    round_contacts(component,body,"Rounded support rims",rims,"0.8 mm")
    return first_body(component, "Tray")


def build_roof(component, v):
    set_stage("roof.frame")
    bars = (
        ("left", 0.0, 0.0, v["frame_t"], v["roof_wid"], "0 mm", "0 mm", "frame_t", "roof_wid"),
        ("right", v["roof_len"] - v["frame_t"], 0.0, v["roof_len"], v["roof_wid"],
         "roof_len - frame_t", "0 mm", "roof_len", "roof_wid"),
        ("front", 0.0, v["hook_toe_y0"]-2, v["roof_len"], v["frame_t"], "0 mm", "hook_toe_y0 - 2 mm", "roof_len", "frame_t"),
        ("rear", 0.0, v["roof_wid"] - v["frame_t"], v["roof_len"], v["roof_wid"],
         "0 mm", "roof_wid - frame_t", "roof_len", "roof_wid"),
    )
    body = None
    for name, x0, y0, x1, y1, x0e, y0e, x1e, y1e in (bars[0],bars[2],bars[1],bars[3]):
        sketch = new_sketch(component, component.xYConstructionPlane, "Roof bar %s" % name)
        xy_rect(sketch, x0, y0, x1, y1, 0.0, x0e, y0e, x1e, y1e)
        require_sketch(sketch)
        extrude(
            component, only_profile(sketch), "frame_h", JOIN if body else NEW_BODY, "Roof bar %s join" % name,
            participants=[body] if body else None, start_expr="foot_h")
        body = first_body(component, "Roof")

    set_stage("roof.feet")
    feet = (
        (0.0, 0.0, "0 mm", "0 mm"),
        (v["roof_len"] - v["foot_x"], 0.0, "roof_len - foot_x", "0 mm"),
        (0.0, v["roof_wid"] - v["foot_y"], "0 mm", "roof_wid - foot_y"),
        (v["roof_len"] - v["foot_x"], v["roof_wid"] - v["foot_y"],
         "roof_len - foot_x", "roof_wid - foot_y"),
    )
    for index, (x, y, xe, ye) in enumerate(feet, start=1):
        sketch = new_sketch(component, component.xYConstructionPlane, "Roof foot %d" % index)
        # Keep the front edge aligned with the R2 latch.
        front = index <= 2
        xy_rect(sketch, x, v["hook_toe_y0"]-2 if front else y,
                x + v["foot_x"], y + v["foot_y"], 0.0,
                xe, "hook_toe_y0 - 2 mm" if front else ye,
                "%s + foot_x" % xe, "%s + foot_y" % ye)
        require_sketch(sketch)
        extrude(component, only_profile(sketch), "foot_h", JOIN, "Roof foot %d join" % index,
                participants=[body])
        body = first_body(component, "Roof")

    # Press the two beams inward before removing the canopy.
    for name, y, ye, toe, toe_e in (
        ("Front", "hook_beam_y0 - 2 mm", "hook_beam_y0 - 2 mm",
         "hook_toe_y0 - 2 mm", "hook_toe_y0 - 2 mm"),
        ("Rear", "roof_wid - (hook_beam_y0 - 2 mm) - hook_beam_d",
         "roof_wid - (hook_beam_y0 - 2 mm) - hook_beam_d",
         "roof_wid - (hook_toe_y0 - 2 mm) - hook_toe_d",
         "roof_wid - (hook_toe_y0 - 2 mm) - hook_toe_d"),
    ):
        block(component, body, name+" beam", "hook_x", ye, "hook_w", "hook_beam_d",
              "-tray_thk-2 mm", "foot_h+tray_thk+2 mm")
        block(component, body, name+" toe", "hook_x", toe_e, "hook_w", "hook_toe_d",
              "-tray_thk-2 mm", "1.8 mm")

        # Keep the neck clear of the tray but print the long beam flush with the frame.
        block(component,body,name+" beam backing","hook_x",toe_e,"hook_w","hook_toe_d",
              "0.6 mm","foot_h - 0.6 mm")

    set_stage("roof.louvers")
    add_louver(component, body, v, 0, "1 mm")
    body = first_body(component, "Roof")
    if v["louver_count"] > 1:
        # Pattern the last join feature.
        louver_feature = component.features.extrudeFeatures.itemByName("Roof louver join")
        pattern_feature(
            component, louver_feature, component.xConstructionAxis,
            "louver_count", "louver_pitch", "Roof louver row")
    body = first_body(component, "Roof")
    for i in (1,2):
        block(component,body,"Cross rib %d"%i,"frame_t-1 mm",
              "frame_t + (roof_wid-2*frame_t)*%d/3 - rib_w/2"%i,
              "roof_len-2*frame_t+2 mm","rib_w","foot_h","frame_h")
    return first_body(component, "Roof")


def add_louver(component, body, v, index, x_expr):
    y_plane = v["frame_t"] - 1.0
    plane = offset_plane_to(
        component, component.xZConstructionPlane, "frame_t - 1 mm",
        "Roof louver plane", "y", y_plane)
    sketch = new_sketch(component, plane, "Roof louver")
    angle = math.radians(v["louver_angle"])
    span = v["louver_span"]
    land = v["louver_land"]
    x0 = 1.0
    z0 = v["louver_z0"]
    dx = span * math.cos(angle)
    dz = span * math.sin(angle)
    corners = (
        (x0, y_plane, z0),
        (x0 + dx, y_plane, z0 + dz),
        (x0 + dx + land, y_plane, z0 + dz),
        (x0 + land, y_plane, z0),
    )
    lines = sketch.sketchCurves.sketchLines
    constraints = sketch.geometricConstraints
    sketch_pts = [sketch.modelToSketchSpace(point(*c)) for c in corners]
    e0 = lines.addByTwoPoints(sketch_pts[0], sketch_pts[1])
    e1 = lines.addByTwoPoints(e0.endSketchPoint, sketch_pts[2])
    e2 = lines.addByTwoPoints(e1.endSketchPoint, sketch_pts[3])
    e3 = lines.addByTwoPoints(e2.endSketchPoint, e0.startSketchPoint)
    constraints.addParallel(e0, e2)
    constraints.addParallel(e1, e3)
    constrain_hv_line(sketch, e1, corners[1], corners[2])

    guide = lines.addByTwoPoints(
        sketch.modelToSketchSpace(point(0, y_plane, z0)),
        sketch.modelToSketchSpace(point(12, y_plane, z0)))
    guide.isConstruction = True
    constrain_hv_line(sketch, guide, (0.0, y_plane, z0), (12.0, y_plane, z0))
    locate_point(sketch, guide.startSketchPoint, (0.0, y_plane, z0), ("0 mm", None, "louver_z0"))
    horiz, _vert, _d = plane_axes(sketch)
    dim_distance(
        sketch, guide.startSketchPoint, guide.endSketchPoint,
        HORIZONTAL if horiz[0] == "x" else VERTICAL, "12 mm")

    locate_point(sketch, e0.startSketchPoint, corners[0], (x_expr, None, "louver_z0"))
    dim_distance(sketch, e0.startSketchPoint, e0.endSketchPoint, ALIGNED, "louver_span")
    dim_distance(sketch, e1.startSketchPoint, e1.endSketchPoint, ALIGNED, "louver_land")
    text = sketch.modelToSketchSpace(point(x0 + 4.0, y_plane, z0 + 2.0))
    dim_angle(sketch, guide, e0, "louver_angle", text)
    require_sketch(sketch)
    extrude(
        component, only_profile(sketch), "roof_wid - 2 * frame_t + 2 mm", JOIN, "Roof louver join",
        participants=[body],
        negative=extent_negative(plane, "y", True))


def sketch_audit(design):
    total = 0
    unlocked = []
    errors = []
    for component in design.allComponents:
        try:
            sketches = component.sketches
        except Exception as error:
            errors.append({"owner": component.name, "error": str(error)})
            continue
        for sketch in sketches:
            total += 1
            try:
                constrained = bool(sketch.isFullyConstrained)
            except Exception as error:
                errors.append({"owner": component.name, "sketch": sketch.name, "error": str(error)})
                continue
            if not constrained:
                unlocked.append({
                    "owner": component.name,
                    "sketch": sketch.name,
                    "visible": bool(sketch.isVisible),
                })
    return {"sketch_count": total, "unconstrained_sketches": unlocked, "sketch_errors": errors}


def timeline_health(design):
    unhealthy = []
    for index in range(design.timeline.count):
        item = design.timeline.item(index)
        if item.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            unhealthy.append({
                "index": index,
                "name": item.name,
                "message": item.errorOrWarningMessage,
            })
    return {"timeline_count": design.timeline.count, "unhealthy": unhealthy}


def collect_component_bodies(design):
    bodies = []
    for component in design.allComponents:
        for index in range(component.bRepBodies.count):
            bodies.append(component.bRepBodies.item(index))
    return bodies


def occurrence_bodies(root):
    bodies = []
    for index in range(root.allOccurrences.count):
        occurrence = root.allOccurrences.item(index)
        for body_index in range(occurrence.bRepBodies.count):
            bodies.append(occurrence.bRepBodies.item(body_index))
    return bodies


def interference_pairs(design, root):
    bodies = occurrence_bodies(root)
    if len(bodies) < 2:
        return []
    interference_input = design.createInterferenceInput(collection(bodies))
    interference_input.areCoincidentFacesIncluded = False
    results = design.analyzeInterference(interference_input)
    pairs = []
    for index in range(results.count):
        result = results.item(index)
        pairs.append({
            "one": result.entityOne.name if result.entityOne else "?",
            "two": result.entityTwo.name if result.entityTwo else "?",
        })
    return pairs


def body_report(body):
    box = body.boundingBox
    return {
        "solid": bool(body.isSolid),
        "volume_mm3": round(body.physicalProperties.volume * 1000.0, 1),
        "size_mm": [
            round((box.maxPoint.x - box.minPoint.x) * 10.0, 3),
            round((box.maxPoint.y - box.minPoint.y) * 10.0, 3),
            round((box.maxPoint.z - box.minPoint.z) * 10.0, 3),
        ],
    }


def audit_design(design, values, extras):
    if not design.computeAll():
        fail("Recompute failed")
    report = {}
    report.update(sketch_audit(design))
    report.update(timeline_health(design))
    report["interference"] = interference_pairs(design, design.rootComponent)
    report["components"] = []
    solids = 0
    parts = {}
    for component in design.allComponents:
        if component == design.rootComponent:
            if component.bRepBodies.count:
                fail("Root component owns unexpected bodies")
            continue
        report["components"].append({
            "name": component.name,
            "bodies": component.bRepBodies.count,
            "sketches": component.sketches.count,
        })
        if component.bRepBodies.count != 1:
            fail("%s has %d bodies" % (component.name, component.bRepBodies.count))
        body = component.bRepBodies.item(0)
        parts[component.name] = body_report(body)
        if body.isSolid:
            solids += 1
        else:
            fail("%s is not a solid" % component.name)
    report["parts"] = parts
    report["solid_count"] = solids
    report["self_check"] = extras
    report["parameters"] = {name: values[name] for name, _e, _u, _c in USER_PARAMETERS}

    failures = []
    if report["unhealthy"]:
        failures.append("Unhealthy timeline: " + ", ".join(item["name"] for item in report["unhealthy"]))
    if report["sketch_errors"]:
        failures.append("Sketch access errors")
    if report["unconstrained_sketches"]:
        names = ["%s/%s" % (item["owner"], item["sketch"]) for item in report["unconstrained_sketches"]]
        failures.append("Unconstrained sketches (%d/%d): %s" % (
            len(report["unconstrained_sketches"]), report["sketch_count"], ", ".join(names)))
    if solids != 3:
        failures.append("Expected 3 solids, found %d" % solids)
    if report["interference"]:
        failures.append("Interference detected")
    enc = parts.get("Enclosure")
    if enc:
        size = enc["size_mm"]
        if abs(size[0] - values["enc_len"]) > 0.6 or abs(size[1] - values["enc_wid"]) > 0.6:
            failures.append("Enclosure footprint drifted from user parameters")
        if abs(size[2] - values["enc_hgt"]) > 0.6:
            failures.append("Enclosure height drifted from user parameters")
    if failures:
        fail("; ".join(failures))
    return report


def write_json(path, payload):
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def export_plate(design):
    """Pack independent Fusion meshes, millimetres, on the 256 mm A1 plate."""
    model = ET.Element("model", unit="millimeter", xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02")
    resources = ET.SubElement(model, "resources")
    build = ET.SubElement(model, "build")
    parts = {c.name: c for c in design.allComponents if c.bRepBodies.count}
    names = ("Enclosure", "Tray", "Roof")
    row_y = 3.45
    for index, name in enumerate(names, 1):
        body = parts[name].bRepBodies.item(0)
        calc = body.meshManager.createMeshCalculator()
        calc.surfaceTolerance = 0.002
        mesh = calc.calculate()
        points = [(p.x*10, -p.y*10, -p.z*10) if name=="Roof" else
                  (p.x*10,p.y*10,p.z*10) for p in mesh.nodeCoordinates]
        xs,ys,zs = zip(*points)
        dx = 128-(min(xs)+max(xs))/2
        dy = row_y - min(ys)
        row_y = max(ys)+dy+4
        if min(xs)+dx < 5 or max(ys)+dy > 253 or max(zs)-min(zs)>256:
            fail("Outside A1 plate: "+name)
        obj = ET.SubElement(resources,"object",id=str(index),type="model",name=name)
        solid = ET.SubElement(obj,"mesh")
        vertices = ET.SubElement(solid,"vertices")
        triangles = ET.SubElement(solid,"triangles")
        ids = {}
        mapping = []
        zmin=min(zs)
        for x,y,z in points:
            xyz = tuple(round(a,5) for a in (x+dx,y+dy,z-zmin))
            if xyz not in ids:
                ids[xyz] = str(len(ids))
                ET.SubElement(vertices,"vertex",dict(zip("xyz",map(str,xyz))))
            mapping.append(ids[xyz])
        indices = mesh.nodeIndices
        for j in range(0,len(indices),3):
            face = [mapping[k] for k in indices[j:j+3]]
            if len(set(face)) != 3:
                fail("Collapsed triangle in "+name)
            ET.SubElement(triangles,"triangle",v1=face[0],v2=face[1],v3=face[2])
        ET.SubElement(build,"item",objectid=str(index))
    path = os.path.join(OUTPUT_DIR,"PixelHub-R8.3mf")
    with zipfile.ZipFile(path+".tmp","w",zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml",'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        archive.writestr("_rels/.rels",'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rel0" Target="/3D/3dmodel.model" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        archive.writestr("3D/3dmodel.model",ET.tostring(model,encoding="utf-8",xml_declaration=True))
    os.replace(path+".tmp",path)
    return path


def export_f3d(design):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    final_path = os.path.join(OUTPUT_DIR, F3D_NAME)
    temp_path = os.path.join(OUTPUT_DIR, "PixelHub.exporting.f3d")
    if os.path.exists(temp_path):
        os.remove(temp_path)
    manager = design.exportManager
    if not manager.execute(manager.createFusionArchiveExportOptions(temp_path)):
        fail("F3D export failed: " + temp_path)
    os.replace(temp_path, final_path)
    if not os.path.isfile(final_path) or os.path.getsize(final_path) < 64:
        fail("F3D export is missing or empty")
    return final_path


def build_document(app):
    set_stage("document")
    document = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    document.name = "PixelHub"
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        fail("Active product is not a Fusion design")
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    design.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    create_user_parameters(design)
    values = read_parameter_values(design)
    extras = self_check_values(values)

    root = design.rootComponent
    enclosure = add_component(root, "Enclosure", 0.0, 0.0, 0.0)
    tray = add_component(
        root, "Tray",
        values["wall"] + values["side_fit"],
        values["wall"] + values["tray_clear"],
        values["tray_z"])
    roof = add_component(
        root, "Roof",
        values["wall"] + values["tray_clear"] + 2.0,
        values["wall"] + values["tray_clear"] + 2.0,
        values["tray_z"] + values["tray_thk"])

    build_enclosure(enclosure.component, values)
    build_tray(tray.component, values)
    build_roof(roof.component, values)
    return design, values, extras


def run_build():
    set_stage("start")
    audit_path = os.path.join(OUTPUT_DIR, AUDIT_NAME)
    write_json(audit_path, {"success": False, "status": "running", "command_id": CMD_ID})
    app = adsk.core.Application.get()
    report = {
        "success": False,
        "status": "error",
        "command_id": CMD_ID,
        "panel": "Design/Utilities/Add-ins",
        "output_dir": OUTPUT_DIR,
    }
    try:
        design, values, extras = build_document(app)
        set_stage("audit")
        try:
            audit = audit_design(design, values, extras)
        except Exception:
            report.update(sketch_audit(design))
            report.update(timeline_health(design))
            raise
        set_stage("export")
        f3d_path = export_f3d(design)
        report.update(audit)
        set_stage("readback")
        manager=app.importManager
        doc=manager.importToNewDocument(manager.createFusionArchiveImportOptions(f3d_path))
        reopened=adsk.fusion.Design.cast(doc.products.itemByProductType("DesignProductType"))
        for key,expr in [("readback",None),("wider","70 mm"),("restored","69.54 mm")]:
            if expr:
                reopened.userParameters.itemByName("phone_wid").expression=expr
            vals=read_parameter_values(reopened)
            report[key]=audit_design(reopened,vals,self_check_values(vals))
        height=reopened.userParameters.itemByName("enc_hgt")
        for key,expr in [("deeper","42.15 mm"),("baseline","38.15 mm")]:
            height.expression=expr
            vals=read_parameter_values(reopened)
            report[key]=audit_design(reopened,vals,self_check_values(vals))
        set_stage("plate")
        try:
            plate = export_plate(reopened)
        finally:
            doc.close(False)
        app.activeViewport.fit()
        report["exports"] = {"plate": plate, "f3d": f3d_path, "audit": audit_path}
        report["success"] = True
        report["status"] = "ok"
        app.log("PixelHub build OK: " + f3d_path)
    except Exception:
        report["error"] = traceback.format_exc()
        report["stage"] = _stage
        app.log("PixelHub build failed:\n" + report["error"])
    write_json(audit_path, report)
    return report


class ExecuteHandler(adsk.core.CommandEventHandler):
    def __init__(self):
        super().__init__()

    def notify(self, args):
        run_build()


class CreatedHandler(adsk.core.CommandCreatedEventHandler):
    def __init__(self):
        super().__init__()
        self.execute_handler = ExecuteHandler()
        _handlers.append(self.execute_handler)

    def notify(self, args):
        command = args.command
        command.isAutoExecute = True
        command.isRepeatable = False
        if not command.execute.add(self.execute_handler):
            fail("Unable to attach PixelHubBuild execute handler")


def toolbar_panel(ui):
    workspace = ui.workspaces.itemById(WORKSPACE_ID)
    if workspace is None:
        fail("Design workspace FusionSolidEnvironment is missing")
    panel = workspace.toolbarPanels.itemById(PANEL_ID)
    if panel is None:
        fail("Solid Scripts Add-ins panel is missing")
    return panel


def run(context):
    app = adsk.core.Application.get()
    ui = app.userInterface
    try:
        panel = toolbar_panel(ui)
        existing_control = panel.controls.itemById(CMD_ID)
        if existing_control:
            existing_control.deleteMe()
        existing_definition = ui.commandDefinitions.itemById(CMD_ID)
        if existing_definition:
            existing_definition.deleteMe()
        definition = ui.commandDefinitions.addButtonDefinition(CMD_ID, CMD_NAME, CMD_DESCRIPTION)
        created = CreatedHandler()
        _handlers.append(created)
        if not definition.commandCreated.add(created):
            fail("Unable to attach PixelHubBuild commandCreated handler")
        if not panel.controls.addCommand(definition):
            fail("Unable to place PixelHubBuild on Solid Scripts Add-ins")
    except Exception:
        app.log("PixelHub add-in start failed:\n" + traceback.format_exc())
        raise


def stop(context):
    app = adsk.core.Application.get()
    ui = app.userInterface
    try:
        panel = toolbar_panel(ui)
        control = panel.controls.itemById(CMD_ID)
        if control:
            control.deleteMe()
    except Exception:
        pass
    definition = ui.commandDefinitions.itemById(CMD_ID)
    if definition:
        definition.deleteMe()
    _handlers.clear()
