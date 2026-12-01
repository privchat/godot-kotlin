using System;
using Godot;

public partial class HandwrittenIntegerWidthsReference : Resource
{
    public bool handwritten_integer_widths(Node parent, MeshLibrary library, Shape3D expectedShape)
    {
        bool ExactShape(int id)
        {
            var rows = library.GetItemShapes(id);
            return rows.Count == 2 && rows[0].AsGodotObject() == expectedShape &&
                rows[1].AsTransform3D().Origin.X == 0.125f;
        }

        var initial = parent.GetChild(0).Name == "Regular" &&
            parent.GetChild<Node2D>(-1, true).Name == "Back" && ExactShape(11);
        var overflow = 1L << 32;
        var childRefused = RefusesOverflow(() => parent.GetChild(checked((int)overflow)));
        var internalChildRefused = RefusesOverflow(() => parent.GetChild(checked((int)-overflow), true));
        var shapeRefused = RefusesOverflow(() => ExactShape(checked((int)(overflow + 11))));
        return initial && childRefused && internalChildRefused && shapeRefused &&
            parent.GetChild(-1, false).Name == "Regular" && ExactShape(11);
    }

    private static bool RefusesOverflow(Action operation)
    {
        try
        {
            operation();
            return false;
        }
        catch (OverflowException)
        {
            return true;
        }
    }
}
