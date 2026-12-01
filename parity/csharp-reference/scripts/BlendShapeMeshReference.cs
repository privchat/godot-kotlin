using Godot;
using Godot.Collections;

public partial class BlendShapeMeshReference : Mesh
{
    private static Array Surface(float height, float z, bool indices)
    {
        var arrays = new Array();
        arrays.Resize((int)ArrayType.Max);
        arrays[(int)ArrayType.Vertex] = new Vector3[] { new(0, 0, z), new(2, 0, z), new(0, height, z) };
        arrays[(int)ArrayType.Normal] = new Vector3[] { Vector3.Back, Vector3.Back, Vector3.Back };
        arrays[(int)ArrayType.Tangent] = new float[] { 1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1 };
        if (indices)
            arrays[(int)ArrayType.Index] = new int[] { 0, 1, 2 };
        return arrays;
    }

    private int _surfaceCount = 1;
    private int _blendCount = 2;

    public void kotlin_set_width_counts(int surfaces, int shapes)
    {
        _surfaceCount = surfaces;
        _blendCount = shapes;
    }

    private int _vertexCount = 3;
    private int _indexCount = 3;
    private uint _surfaceFormat = (uint)(ArrayFormat.FormatBlendShapeMask | ArrayFormat.FormatIndex);
    private uint _primitive = (uint)PrimitiveType.Triangles;

    public void kotlin_set_surface_values(int vertices, int indices, uint format, uint type)
    {
        _vertexCount = vertices;
        _indexCount = indices;
        _surfaceFormat = format;
        _primitive = type;
    }

    public override int _GetSurfaceCount() => _surfaceCount;
    public override int _SurfaceGetArrayLen(int index) => index == 0 ? _vertexCount : 0;
    public override int _SurfaceGetArrayIndexLen(int index) => index == 0 ? _indexCount : 0;
    public override uint _SurfaceGetPrimitiveType(int index) => _primitive;
    public override uint _SurfaceGetFormat(int index) => index == 0 ? _surfaceFormat : 0;
    public override Material _SurfaceGetMaterial(int index) => null;
    public override Dictionary _SurfaceGetLods(int index) => new();
    public override int _GetBlendShapeCount() => _blendCount;
    public override StringName _GetBlendShapeName(int index) => index switch { 0 => new("Tall"), 1 => new("Raised"), _ => new("") };

    public override Array _SurfaceGetArrays(int index) => index == 0 ? Surface(1, 0, true) : new();

    public override Array<Array> _SurfaceGetBlendShapeArrays(int index) =>
        index == 0 ? new() { Surface(3, 0, false), Surface(2, 2, false) } : new();
}
