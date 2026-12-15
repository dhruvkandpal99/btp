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

// Mesh level 2: cells inside a cone that follows the spray, capped by a cylinder, are halved -> 0.25 mm
// r = 3 mm + 1.2|z| from the injector to z = -22.5 mm, where it reaches r = 30 mm;
// below that a cylinder r 30 mm down to z = -60 mm (same as the old level-2 cylinder).
// 1.2 = tan(50 deg), the injected outer edge; the cone contains the level-3 cone with 2 mm margin.
// ~8.3 M cells at 0.25 mm (cylinder r 30 mm all the way: 10.9 M). Cylinder version: refineMeshDict.r2.cyl
// Used by Allrun (MESH_LEVEL >= 2; MESH_ZONES=cyl for the cylinder); applied after level 1.

coordinates
{
    type            global;
    e1              (1 0 0);
    e2              (0 1 0);
    directions      (e1 e2 e3);
}

zone
{
    type            union;
    zoneType        cell;

    nearCone
    {
        type            truncatedCone;
        zoneType        cell;
        point1          (0 0  0);
        radius1         0.003;
        point2          (0 0 -0.0225);
        radius2         0.030;
    }

    farCylinder
    {
        type            cylinder;
        zoneType        cell;
        point1          (0 0 -0.0225);
        point2          (0 0 -0.060);
        radius          0.030;
    }
}

// ************************************************************************* //
