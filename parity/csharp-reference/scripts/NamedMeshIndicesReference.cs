using Godot;
using Godot.Collections;
using System.Linq;

public partial class NamedMeshIndicesReference : Resource
{
    private Dictionary<string, int[]> _sets = new();

    [Export]
    public Dictionary<string, int[]> namedIndices
    {
        get => CopySets(_sets);
        set => _sets = CopySets(value);
    }

    public Dictionary<string, int[]> echo_indices(Dictionary<string, int[]> input) => CopySets(input);

    public bool apply_indices(ArrayMesh mesh, string name)
    {
        if (!_sets.TryGetValue(name, out var indices))
            return false;
        var vertices = new[] { new Vector3(0, 0, 0), new Vector3(3, 0, 0), new Vector3(3, 2, 0), new Vector3(0, 2, 0) };
        if (indices.Length == 0 || indices.Length % 3 != 0 || indices.Any(i => i < 0 || i >= vertices.Length))
            return false;
        var arrays = new Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = vertices;
        arrays[(int)Mesh.ArrayType.Index] = indices;
        var before = mesh.GetSurfaceCount();
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
        return mesh.GetSurfaceCount() == before + 1;
    }

    private static Dictionary<string, int[]> CopySets(Dictionary<string, int[]> input)
    {
        var copy = new Dictionary<string, int[]>();
        foreach (var entry in input)
            copy.Add(entry.Key, (int[])entry.Value.Clone());
        return copy;
    }
}
