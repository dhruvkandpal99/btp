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

// Mesh level 2: cells inside this cylinder are halved in x, y and z -> 0.25 mm
// cylinder radius 30 mm, from the top wall (injector) down to z = -60 mm
// spray body: ECN liquid width ~46 mm at z = 25 mm, ~60-66 mm at 35 mm
// Used by Allrun (MESH_LEVEL >= 2); applied after the previous levels.

coordinates
{
    type            global;
    e1              (1 0 0);
    e2              (0 1 0);
    directions      (e1 e2 e3);
}

zone
{
    type            cylinder;
    point1          (0 0  0.001);
    point2          (0 0 -0.06);
    radius          0.03;
}

// ************************************************************************* //
