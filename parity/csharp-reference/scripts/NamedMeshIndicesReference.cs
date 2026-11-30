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

    public long edit_mesh(ArrayMesh mesh, ImporterMesh importer, MeshDataTool data, SurfaceTool tool)
    {
        mesh.SurfaceSetName(0, "surface");
        importer.SetSurfaceName(0, "imported");
        if (data.CreateFromSurface(mesh, 0) != Error.Ok)
            return 0;
        data.SetVertex(0, new Vector3(-1, 0, 0));
        tool.Begin(Mesh.PrimitiveType.Triangles);
        tool.SetSmoothGroup(uint.MaxValue);
        tool.AddVertex(Vector3.Zero);
        tool.AddVertex(Vector3.Right);
        tool.AddVertex(Vector3.Up);
        tool.AddIndex(0);
        tool.AddIndex(1);
        tool.AddIndex(2);
        long result = 0;
        if (mesh.GetSurfaceCount() == 1 && mesh.SurfaceGetName(0) == "surface" &&
            mesh.SurfaceGetArrays(0)[(int)Mesh.ArrayType.Index].AsInt32Array().SequenceEqual(new[] { 0, 1, 2, 0, 2, 3 })) result += 1;
        if (importer.GetSurfaceName(0) == "imported" &&
            importer.GetSurfacePrimitiveType(0) == Mesh.PrimitiveType.Triangles) result += 2;
        if (data.GetVertex(0) == new Vector3(-1, 0, 0) && data.GetFaceVertex(0, 0) == 0) result += 4;
        if (tool.CommitToArrays()[(int)Mesh.ArrayType.Index].AsInt32Array().SequenceEqual(new[] { 0, 1, 2 })) result += 8;
        return result;
    }

    private static Dictionary<string, int[]> CopySets(Dictionary<string, int[]> input)
    {
        var copy = new Dictionary<string, int[]>();
        foreach (var entry in input)
            copy.Add(entry.Key, (int[])entry.Value.Clone());
        return copy;
    }
}
