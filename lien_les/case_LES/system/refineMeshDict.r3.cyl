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

// Mesh level 3: cells inside this cylinder are halved in x, y and z -> 0.125 mm
// cylinder radius 8 mm, from the top wall (injector) down to z = -12 mm
// near nozzle: the 8 plumes are 2.7 mm apart at 5 mm, ~8 mm apart at 12 mm (Lien finest cell 125 um)
// Used by Allrun (MESH_LEVEL >= 3); applied after the previous levels.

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
    point2          (0 0 -0.012);
    radius          0.008;
}

// ************************************************************************* //
