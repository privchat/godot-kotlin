using Godot;
using Godot.Collections;
using System.Linq;

public partial class NamedMeshTangentsReference : Resource
{
    private Dictionary<string, Vector4[]> _sets = new();

    [Export]
    public Dictionary<string, Vector4[]> namedTangents
    {
        get => CopySets(_sets);
        set => _sets = CopySets(value);
    }

    public Dictionary<string, Vector4[]> echo_tangents(Dictionary<string, Vector4[]> input) => CopySets(input);

    public bool append_surface(ImporterMesh target, string name)
    {
        if (!_sets.TryGetValue(name, out var tangents) || tangents.Length != 3 || tangents.Any(v => !ValidTangent(v)))
            return false;
        var arrays = new Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = new[] { Vector3.Zero, new Vector3(2, 0, 0), new Vector3(0, 2, 0) };
        arrays[(int)Mesh.ArrayType.Normal] = new[] { Vector3.Back, Vector3.Back, Vector3.Back };
        arrays[(int)Mesh.ArrayType.Tangent] = tangents.SelectMany(v => new[] { v.X, v.Y, v.Z, v.W }).ToArray();
        var before = target.GetSurfaceCount();
        target.AddSurface(Mesh.PrimitiveType.Triangles, arrays, name: name);
        return target.GetSurfaceCount() == before + 1;
    }

    private static bool ValidTangent(Vector4 value) =>
        value.Z == 0 && (value.W == 1 || value.W == -1) &&
        System.Math.Abs((double)value.X * value.X + (double)value.Y * value.Y - 1.0) < 0.00001;

    private static Dictionary<string, Vector4[]> CopySets(Dictionary<string, Vector4[]> input)
    {
        var copy = new Dictionary<string, Vector4[]>();
        foreach (var entry in input)
            copy.Add(entry.Key, (Vector4[])entry.Value.Clone());
        return copy;
    }
}
