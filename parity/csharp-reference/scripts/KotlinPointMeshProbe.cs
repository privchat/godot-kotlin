using Godot;
using Godot.Collections;

public partial class KotlinPointMeshProbe : PrimitiveMesh
{
    private int mode;
    private int calls;

    public void kotlin_set_point_mode(int value) => mode = value;

    public int kotlin_point_calls() => calls;

    public override Array _CreateMeshArray()
    {
        calls++;
        var arrays = new Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        var first = new Vector3(2, 3, 4);
        arrays[(int)Mesh.ArrayType.Vertex] = mode == 1
            ? new Vector3[] { first, new(5, 7, 9) }
            : new Vector3[] { first };
        if (mode == 1)
            arrays[(int)Mesh.ArrayType.Index] = new int[] { 1, 0 };
        return arrays;
    }
}
