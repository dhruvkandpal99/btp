"""
Mesh pictures and numbers for the report, the same for every mesh level.

Run with ParaView's command-line Python (no window needed), from the run folder:

    pvbatch tools/mesh_snapshots.py . --label "L1"
    (Ganga:  module load paraview/5.10.1, then the same; if it complains about a
     display, add --force-offscreen-rendering right after pvbatch)

It writes <case>/validation/mesh/:
    side_full.png     vertical cut through the injector axis, whole chamber
    side_nozzle.png   same cut, zoomed on the first 25 mm below the nozzle
    top_z5mm.png      horizontal cut 5 mm below the nozzle (the 8 plumes' region)
    mesh_stats.txt    cell count and quality from log.checkMesh, plus how many
                      cells there are of each size
    mesh_view.pvsm    ParaView state: File > Load State in the ParaView window
                      gives the same views to look around in

Colour = cell edge length in mm (cube root of the cell volume), log scale, so
each refinement level (1 -> 0.5 -> 0.25 -> 0.125 mm) is its own colour band.
Cuts are placed slightly off the cell faces (y = 0.2 mm, z = -5.1 mm): a cut
exactly on faces gives odd triangles and slivers.

Geometry (system/blockMeshDict): 100 mm cube, x, y in [-50, 50] mm,
z in [-100, 0] mm, injector tip at the origin, spray along -z.
Tested with ParaView 5.13; written for 5.10-5.13.
"""
import argparse
import math
import os
import re
import sys

from paraview.simple import (Calculator, CellSize, ColorBy, CreateView,
                             GetColorTransferFunction, GetScalarBar,
                             OpenFOAMReader, Render, SaveScreenshot, SaveState,
                             Show, Slice, Text, Transform, Clip, servermanager)

MM = 1e-3
W, H = 2400, 1600            # picture size in pixels


def set_if(proxy, name, value):
    """Set a property only if this ParaView version has it."""
    if name in proxy.ListProperties():
        setattr(proxy, name, value)
        return True
    return False


def parse_checkmesh(path):
    out = {}
    if not os.path.isfile(path):
        return out
    t = open(path).read()
    for key, rx in [
        ("cells", r"^\s*cells:\s+(\d+)"),
        ("points", r"^\s*points:\s+(\d+)"),
        ("faces", r"^\s*faces:\s+(\d+)"),
        ("hexahedra", r"^\s*hexahedra:\s+(\d+)"),
        ("polyhedra", r"^\s*polyhedra:\s+(\d+)"),
        ("max non-orthogonality", r"non-orthogonality Max:\s*([\d.eE+-]+)"),
        ("average non-orthogonality", r"non-orthogonality Max:.*average:\s*([\d.eE+-]+)"),
        ("max skewness", r"Max skewness\s*=\s*([\d.eE+-]+)"),
        ("max aspect ratio", r"Max aspect ratio\s*=\s*([\d.eE+-]+)"),
    ]:
        m = re.search(rx, t, re.M)
        if m:
            out[key] = m.group(1)
    out["result"] = "Mesh OK" if re.search(r"^\s*Mesh OK\.", t, re.M) else \
        ("FAILED" if "Failed" in t else "unknown")
    return out


def size_table(volume_source):
    """Number of cells in each size class (edge length = V^(1/3))."""
    from vtk.util.numpy_support import vtk_to_numpy
    import numpy as np
    data = servermanager.Fetch(volume_source)
    if data.IsA("vtkMultiBlockDataSet"):
        it = data.NewIterator()
        it.InitTraversal()
        arrays = []
        while not it.IsDoneWithTraversal():
            blk = it.GetCurrentDataObject()
            a = blk.GetCellData().GetArray("cellSize")
            if a is not None:
                arrays.append(vtk_to_numpy(a))
            it.GoToNextItem()
        h = np.concatenate(arrays)
    else:
        h = vtk_to_numpy(data.GetCellData().GetArray("cellSize"))
    edges = [0, 0.177, 0.354, 0.707, 1.414, 1e9]     # halfway (geometric) between levels
    names = ["~0.125 mm", "~0.25 mm", "~0.5 mm", "~1 mm", "> 1.4 mm (graded edges)"]
    counts = np.histogram(h, bins=edges)[0]
    return h.size, list(zip(names, counts)), float(h.min()), float(h.max())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case", nargs="?", default=".")
    ap.add_argument("--label", default="", help='e.g. "L1" - printed on every picture')
    ap.add_argument("--no-stats", action="store_true",
                    help="skip the cell-size count (saves memory on very large meshes)")
    a = ap.parse_args()

    case = os.path.abspath(a.case)
    if not os.path.isdir(os.path.join(case, "constant", "polyMesh")):
        sys.exit("mesh_snapshots: no constant/polyMesh in %s - run ./Allrun mesh first" % case)
    out = os.path.join(case, "validation", "mesh")
    os.makedirs(out, exist_ok=True)
    foam = os.path.join(case, "case.foam")
    if not os.path.isfile(foam):
        open(foam, "w").close()

    cm = parse_checkmesh(os.path.join(case, "log.checkMesh"))
    ncells = cm.get("cells", "?")
    title = ("%s   " % a.label if a.label else "") + "%s cells" % (
        "{:,}".format(int(ncells)) if ncells.isdigit() else ncells)

    # ---- read the mesh (internal cells only, keep split cells as polyhedra) ----
    rd = OpenFOAMReader(FileName=foam)
    set_if(rd, "MeshRegions", ["internalMesh"])
    rd.CellArrays = []
    for name in ("Decomposepolyhedra", "DecomposePolyhedra"):
        set_if(rd, name, 0)
    rd.UpdatePipeline()

    # cell edge length in mm
    cs = CellSize(Input=rd)
    for name in ("ComputeVertexCount", "ComputeLength", "ComputeArea", "ComputeSum"):
        set_if(cs, name, 0)
    set_if(cs, "ComputeVolume", 1)
    calc = Calculator(Input=cs)
    set_if(calc, "AttributeType", "Cell Data")
    calc.ResultArrayName = "cellSize"
    calc.Function = "abs(Volume)^(1/3)*1000"
    calc.UpdatePipeline()

    # ---- the picture setup ----
    view = CreateView("RenderView")
    view.ViewSize = [W, H]
    set_if(view, "OrientationAxesVisibility", 0)
    set_if(view, "UseColorPaletteForBackground", 0)
    set_if(view, "BackgroundColorMode", "Single Color")
    view.Background = [1, 1, 1]
    view.CameraParallelProjection = 1

    lut = GetColorTransferFunction("cellSize")
    set_if(lut, "AutomaticRescaleRangeMode", "Never")
    lut.ApplyPreset("Viridis (matplotlib)", True)
    lut.RescaleTransferFunction(0.1, 4.0)
    lut.UseLogScale = 1

    def fix_colours():
        # Show/ColorBy may rescale to the data range: put the fixed range back,
        # so every level uses the same colour for the same cell size
        set_if(lut, "AutomaticRescaleRangeMode", "Never")
        lut.RescaleTransferFunction(0.1, 4.0)
        lut.UseLogScale = 1

    txt = Text(Text=title)

    def picture(fname, origin, normal, focus_mm, half_height_mm, edges, label, axes,
                window=None):
        sl = Slice(Input=calc)
        sl.SliceType = "Plane"
        sl.SliceType.Origin = origin
        sl.SliceType.Normal = normal
        for name in ("Triangulatetheslice", "TriangulateTheSlice"):
            set_if(sl, name, 0)
        # coordinates in mm from here on (only the cut is scaled, not the mesh)
        tr = Transform(Input=sl)
        tr.Transform.Scale = [1000.0, 1000.0, 1000.0]
        shown = tr
        if window:
            # keep only the whole cells inside the zoom window, so the mm axes
            # are drawn around what the picture shows
            lo, hi = window
            shown = Clip(Input=tr)
            shown.ClipType = "Box"
            set_if(shown.ClipType, "UseReferenceBounds", 0)
            shown.ClipType.Position = lo
            shown.ClipType.Length = [hi[i] - lo[i] for i in range(3)]
            set_if(shown, "Crinkleclip", 1)
            set_if(shown, "Invert", 1)
        d = Show(shown, view)
        ColorBy(d, ("CELLS", "cellSize"))
        fix_colours()
        d.SetRepresentationType("Surface With Edges" if edges else "Surface")
        set_if(d, "EdgeColor", [0.15, 0.15, 0.15])
        set_if(d, "LineWidth", 0.5)
        d.SetScalarBarVisibility(view, True)
        bar = GetScalarBar(lut, view)
        bar.Title = "cell edge length [mm]"
        set_if(bar, "ComponentTitle", "")
        set_if(bar, "TitleColor", [0, 0, 0])
        set_if(bar, "LabelColor", [0, 0, 0])
        set_if(bar, "UseCustomLabels", 1)
        set_if(bar, "CustomLabels", [0.125, 0.25, 0.5, 1.0, 2.0, 4.0])
        set_if(bar, "AddRangeLabels", 0)
        set_if(bar, "RangeLabelFormat", "%-#6.3g")
        set_if(bar, "LabelFormat", "%-#6.3g")
        set_if(bar, "WindowLocation", "Upper Right Corner")
        set_if(bar, "TitleFontSize", 24)
        set_if(bar, "LabelFontSize", 22)
        set_if(bar, "ScalarBarLength", 0.5)
        set_if(bar, "ScalarBarThickness", 24)
        # axes with mm labels around the cut
        g = d.DataAxesGrid
        g.GridAxesVisibility = 1
        for k, v in (("XTitle", axes[0]), ("YTitle", axes[1]), ("ZTitle", axes[2])):
            set_if(g, k, v)
        for k in ("XTitleColor", "YTitleColor", "ZTitleColor",
                  "XLabelColor", "YLabelColor", "ZLabelColor", "GridColor"):
            set_if(g, k, [0, 0, 0])
        for k in ("XTitleFontSize", "YTitleFontSize", "ZTitleFontSize"):
            set_if(g, k, 24)
        for k in ("XLabelFontSize", "YLabelFontSize", "ZLabelFontSize"):
            set_if(g, k, 20)
        txt.Text = "%s\n%s" % (title, label)
        td = Show(txt, view)
        set_if(td, "Color", [0, 0, 0])
        set_if(td, "FontSize", 28)
        set_if(td, "WindowLocation", "Upper Left Corner")
        set_if(td, "Justification", "Left")

        # side cut: look along +y (x right, z up); horizontal cut: look down -z (x right, y up)
        side = abs(float(normal[2])) < 0.5
        view.CameraFocalPoint = focus_mm
        view.CameraPosition = ([focus_mm[0], focus_mm[1] - 500, focus_mm[2]] if side
                               else [focus_mm[0], focus_mm[1], focus_mm[2] + 500])
        view.CameraViewUp = [0, 0, 1] if side else [0, 1, 0]
        view.CameraParallelScale = half_height_mm
        fix_colours()
        Render(view)
        path = os.path.join(out, fname)
        SaveScreenshot(path, view, ImageResolution=[W, H])
        print("  wrote " + os.path.relpath(path, case))
        return sl, d

    print("mesh_snapshots: %s  (%s)" % (case, title))
    # vertical cut through the injector axis (looking along +y: x right, z up)
    side_axes = ("x [mm]", "", "z [mm]")
    sl1, d1 = picture("side_full.png", [0, 0.2 * MM, 0], [0, 1, 0],
                      [0, 0, -48], 60, True,
                      "vertical cut through the nozzle (y = 0.2 mm), whole chamber",
                      side_axes)
    d1.Visibility = 0
    sl2, d2 = picture("side_nozzle.png", [0, 0.2 * MM, 0], [0, 1, 0],
                      [0, 0, -11.5], 16.5, True,
                      "same cut, first 25 mm below the nozzle (nozzle at the top centre)",
                      side_axes, window=([-16, -1, -25], [16, 1, 0.5]))
    d2.Visibility = 0
    sl3, d3 = picture("top_z5mm.png", [0, 0, -5.1 * MM], [0, 0, 1],
                      [0, 1.2, -5.1], 12.5, True,
                      "horizontal cut 5 mm below the nozzle, seen from above",
                      ("x [mm]", "y [mm]", ""),
                      window=([-12, -9, -6], [12, 9, -4]))
    # leave the whole-chamber side view on for the saved state
    d1.Visibility = 1
    d3.Visibility = 0
    view.CameraFocalPoint = [0, 0, -48]
    view.CameraPosition = [0, -500, -48]
    view.CameraViewUp = [0, 0, 1]
    view.CameraParallelScale = 60
    SaveState(os.path.join(out, "mesh_view.pvsm"))
    print("  wrote " + os.path.relpath(os.path.join(out, "mesh_view.pvsm"), case))

    # ---- numbers ----
    lines = ["Mesh summary  %s" % (a.label or ""), "case: %s" % case, ""]
    if cm:
        lines.append("from log.checkMesh:")
        for k in ("result", "cells", "points", "faces", "hexahedra", "polyhedra",
                  "max non-orthogonality", "average non-orthogonality",
                  "max skewness", "max aspect ratio"):
            if k in cm:
                lines.append("  %-27s %s" % (k, cm[k]))
    else:
        lines.append("(no log.checkMesh in the case - run checkMesh > log.checkMesh)")
    if not a.no_stats:
        n, table, hmin, hmax = size_table(calc)
        lines += ["", "cells by size (edge length = cube root of volume):"]
        for name, c in table:
            lines.append("  %-26s %10d  (%4.1f %%)" % (name, c, 100.0 * c / n))
        lines.append("  %-26s %10d" % ("total", n))
        lines.append("  smallest %.3f mm, largest %.3f mm" % (hmin, hmax))
    stats = os.path.join(out, "mesh_stats.txt")
    open(stats, "w").write("\n".join(lines) + "\n")
    print("  wrote " + os.path.relpath(stats, case))
    print("\n".join(lines))


main()
