using Godot;
using System.Globalization;
using System.IO;

[Tool]
public partial class ShapeConverter : EditorResourceConversionPlugin
{
    public override string _ConvertsTo()
    {
        Note("convert:to");
        return "SphereShape3D";
    }

    public override bool _Handles(Resource resource)
    {
        bool handles = resource is BoxShape3D;
        Note($"convert:handles:{resource?.GetClass()}={handles.ToString().ToLowerInvariant()}");
        return handles;
    }

    public override Resource _Convert(Resource resource)
    {
        if (resource is not BoxShape3D box)
            return null;

        float radius = box.Size.X / 2;
        Note(string.Create(CultureInfo.InvariantCulture,
            $"convert:convert:BoxShape3D size.x={box.Size.X:0.0} -> SphereShape3D radius={radius:0.0}"));
        return new SphereShape3D { Radius = radius };
    }

    private static void Note(string message)
    {
        if (System.Environment.GetEnvironmentVariable("GODOT_KOTLIN_PIPELINE_LOG") is { Length: > 0 } path)
            File.AppendAllText(path, message + "\n");
    }
}
