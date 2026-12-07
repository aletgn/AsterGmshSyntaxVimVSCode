SetFactory("OpenCASCADE");
Geometry.OCCBooleanPreserveNumbering = 1;
Box(1) = {0, 0, 0, 10, 10, 10};
Cylinder(2) = {5, 5, 0, 0, 0, 10, 2};
solids[] = BooleanDifference{ Volume{1}; Delete; }{ Volume{2}; Delete; };
Physical Volume("Specimen") = {solids[]};

Include "mesh_defaults.geo";
For i In {1:2}
    tag = newp;
    Point(tag) = {i, 0, 0, .5e-2};
EndFor

Function Report
    Printf("Box and Mesh: %g", Sqrt(4));
Return
Call Report;

Field[1] = Distance;
Field[1].PointsList = {tag};
Field[2] = Threshold;
Field[2].InField = 1;
Field[2].SizeMin = .25;
Background Field = 2;
Mesh.MeshSizeMax = 1.0e+1;
Mesh 3;

If(0)
    Curve Loop(10) = {1, 2, 3};
    Transfinite Curve {1} = 8 Using Progression 1.1;
    Extrude {0, 0, 1} { Surface{1}; Layers{2}; Recombine; }
    Geometry.Color.Points = {255, 255, 255};
    View[0].Visible = 1;
EndIf

// Box(3) = {0, 0, 0, 1, 1, 1};
/* Physical Volume
   BooleanUnion and Field */
single = 'Box';
if = 1;
box = 2;
BoxCar = 3;
Mesh = 4;
ordinary = Distance;
x = 2;
x += 1;
