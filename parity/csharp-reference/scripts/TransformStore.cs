// C# counterpart of binding/src/scripts/kotlin/transform_store.kt (P5-329, matrix 1.3 2D/3D 节点与变换类型).
//
// The measured C# mechanism, pinned to the locked 4.8-beta2 checkout (modules/mono/editor/bindings_generator.cpp):
//   * every transform member is a PROPERTY whose body delegates to the generated accessor method —
//     `get => GetRotation();` / `set => SetRotation(value);` (:2792-2827). The property's type is the getter's
//     return type (:2733), and `real_t` becomes `float` through _get_float_type_name_from_meta (:3745-3757).
//   * the accessor ptrcalls, and there `float` is marshalled as `double`: itype.c_type = "double" with the comment
//     "The expected type for 'float' in ptrcall is 'double'" (:4812-4817). The engine agrees — PtrToArg<float> is
//     PtrToArgConvert<float, double> (core/variant/method_ptrcall.h:167), whose encode writes *((double*)p_ptr).
// So C# reaches every member through ONE channel, while Kotlin's Node2D splits between four hand-written
// raw-ptrcall properties and the generated Variant surface. kotlin_channel2d is the cell that measures the split.
//
// Struct equality is exact on both sides: Transform2D.Equals is X.Equals && Y.Equals && Origin.Equals
// (GodotSharp/Core/Transform2D.cs:625-628) and Vector2.Equals is X == other.X && Y == other.Y (Vector2.cs:1080-1083),
// which is what Kotlin's data classes do. The float32 storage is the engine's, so a written 0.1 reads back as the
// same narrowed value here (widened to double for the comparison) as it does in Kotlin.
using Godot;

public partial class TransformStore : Node2D
{
    public string kotlin_state() => "script=TransformStore";

    private static bool Near(double a, double b) => System.Math.Abs(a - b) < 1e-4;
    private static bool Near(Vector2 a, Vector2 b) => Near(a.X, b.X) && Near(a.Y, b.Y);
    private static bool Near(Vector3 a, Vector3 b) => Near(a.X, b.X) && Near(a.Y, b.Y) && Near(a.Z, b.Z);

    public string kotlin_local2d(Vector2 pos, double rot, Vector2 size)
    {
        Position = pos;
        Rotation = (float)rot;
        Scale = size;
        return "pos=" + KFormat.B(Position == pos)
            + " rot=" + KFormat.B((double)Rotation == rot)
            + " scale=" + KFormat.B(Scale == size);
    }

    public string kotlin_channel2d(double deg, double grot, Vector2 gsize) =>
        "rot=" + KFormat.B((double)Rotation == (double)GetRotation())
        + " pos=" + KFormat.B(Position == GetPosition())
        + " scale=" + KFormat.B(Scale == GetScale())
        + " gpos=" + KFormat.B(GlobalPosition == GetGlobalPosition())
        + " deg=" + KFormat.B(Near((double)RotationDegrees, deg))
        + " grot=" + KFormat.B(Near((double)GlobalRotation, grot))
        + " gscale=" + KFormat.B(GlobalScale == gsize);

    public string kotlin_global2d(Vector2 gpos, double grot, Vector2 gsize) =>
        "pos=" + KFormat.B(GlobalPosition == gpos)
        + " rot=" + KFormat.B(Near((double)GlobalRotation, grot))
        + " scale=" + KFormat.B(GlobalScale == gsize);

    // The local answer is exact (the engine's own affine_inverse, node_2d.cpp:298-307); the global readback is one
    // float32 ULP off the target in the engine itself — a GDScript-only witness measured dy=7.62939453125e-06 for
    // this same write — so the landing is asserted within tolerance, not exactly.
    public string kotlin_write_global2d(Vector2 target, Vector2 expectedLocal)
    {
        GlobalPosition = target;
        return "local=" + KFormat.B(Position == expectedLocal)
            + " moved=" + KFormat.B(Near(GlobalPosition, target));
    }

    public string kotlin_transform2d(Transform2D expected, Transform2D expectedGlobal)
    {
        var local = Transform;
        var global = GlobalTransform;
        return "local=" + KFormat.B(local == expected)
            + " global=" + KFormat.B(global == expectedGlobal)
            + " origin=" + KFormat.B(local.Origin == Position)
            + " gorigin=" + KFormat.B(global.Origin == GlobalPosition);
    }

    public string kotlin_skew2d(double value)
    {
        var before = Transform;
        Skew = (float)value;
        bool wrote = (double)Skew == value;
        bool changed = Transform != before;
        Skew = 0f;
        return "wrote=" + KFormat.B(wrote)
            + " restored=" + KFormat.B((double)Skew == 0.0)
            + " changed=" + KFormat.B(changed);
    }

    public string kotlin_roundtrip2d(Vector2 point)
    {
        var global = ToGlobal(point);
        var back = ToLocal(global);
        return "back=" + KFormat.B(Near(back, point)) + " moved=" + KFormat.B(global != point);
    }

    public string kotlin_local3d(Node3D node, Vector3 pos, Vector3 rot, Vector3 size)
    {
        node.Position = pos;
        node.Rotation = rot;
        node.Scale = size;
        return "pos=" + KFormat.B(node.Position == pos)
            + " rot=" + KFormat.B(node.Rotation == rot)
            + " scale=" + KFormat.B(node.Scale == size)
            + " chan=" + KFormat.B(node.GetPosition() == pos && node.GetRotation() == rot && node.GetScale() == size);
    }

    public string kotlin_global3d(Node3D node, Vector3 gpos, Vector3 grot) =>
        "pos=" + KFormat.B(Near(node.GlobalPosition, gpos))
        + " rot=" + KFormat.B(Near(node.GlobalRotation, grot))
        + " chan=" + KFormat.B(Near(node.GetGlobalPosition(), gpos));

    public string kotlin_transform3d(Node3D node, Transform3D expected, Transform3D expectedGlobal)
    {
        var local = node.Transform;
        var global = node.GlobalTransform;
        return "local=" + KFormat.B(local == expected)
            + " global=" + KFormat.B(global == expectedGlobal)
            + " origin=" + KFormat.B(local.Origin == node.Position)
            + " gorigin=" + KFormat.B(global.Origin == node.GlobalPosition);
    }

    public string kotlin_roundtrip3d(Node3D node, Vector3 point)
    {
        var global = node.ToGlobal(point);
        var back = node.ToLocal(global);
        return "back=" + KFormat.B(Near(back, point)) + " moved=" + KFormat.B(global != point);
    }

    public string kotlin_precision(Vector2 npos, double nrot)
    {
        Position = new Vector2(0.1f, 0.2f);
        Rotation = 0.1f;
        return "pos=" + KFormat.B(Position == npos)
            + " rot=" + KFormat.B((double)Rotation == nrot)
            + " narrowed=" + KFormat.B((double)Position.X != 0.1);
    }
}