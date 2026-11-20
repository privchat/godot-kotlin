using Godot;
using Godot.Collections;

public partial class KotlinPrimitiveMeshProbe : BoxMesh
{
    private double width = 2.0;
    private long calls;

    public void kotlin_set_width(double value) => width = value;

    public long kotlin_mesh_calls() => calls;

    public override Array _CreateMeshArray()
    {
        calls++;
        var arrays = new Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = new Vector3[]
        {
            new(0, 0, 0), new((float)width, 0, 0),
            new((float)width, 3, 0), new(0, 3, 0),
        };
        arrays[(int)Mesh.ArrayType.Normal] = new Vector3[] { Vector3.Back, Vector3.Back, Vector3.Back, Vector3.Back };
        arrays[(int)Mesh.ArrayType.TexUV] = new Vector2[] { Vector2.Zero, Vector2.Right, Vector2.One, Vector2.Down };
        arrays[(int)Mesh.ArrayType.Tangent] = new float[] { 1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1 };
        arrays[(int)Mesh.ArrayType.Color] = new Color[] { Colors.Red, Colors.Lime, Colors.Blue, Colors.White };
        arrays[(int)Mesh.ArrayType.TexUV2] = new Vector2[] { Vector2.Zero, new(0.5f, 0), new(0.5f, 0.5f), new(0, 0.5f) };
        arrays[(int)Mesh.ArrayType.Index] = new int[] { 0, 1, 2, 0, 2, 3 };
        return arrays;
    }
}
