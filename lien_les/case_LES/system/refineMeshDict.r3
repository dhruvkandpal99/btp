/*--------------------------------*- C++ -*----------------------------------*\
  =========                 |
  \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\    /   O peration     | Website:  https://openfoam.org
    \\  /    A nd           | Version:  14
     \\/     M anipulation  |
\*---------------------------------------------------------------------------*/
FoamFile
{
    format      ascii;
    class       dictionary;
    location    "system";
    object      refineMeshDict;
}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

// Mesh level 3: cells inside a cone that follows the spray are halved -> 0.125 mm
// r = 1 mm + 1.2|z| from the injector (z = 0) to z = -12 mm (r = 15.4 mm there).
// 1.2 = tan(50 deg): the injected outer edge (plume 35 deg + cone half-angle 15 deg),
// so every plume stays inside; the old cylinder (r 8 mm) lost the plumes from z ~ 7-11 mm.
// ~1.63 M cells at 0.125 mm (cylinder: 1.24 M). Cylinder version: refineMeshDict.r3.cyl
// Used by Allrun (MESH_LEVEL >= 3; MESH_ZONES=cyl for the cylinder); applied after levels 1-2.

coordinates
{
    type            global;
    e1              (1 0 0);
    e2              (0 1 0);
    directions      (e1 e2 e3);
}

zone
{
    type            truncatedCone;
    zoneType        cell;
    point1          (0 0  0);
    radius1         0.001;
    point2          (0 0 -0.012);
    radius2         0.0154;
}

// ************************************************************************* //
