// C# counterpart of binding/src/scripts/kotlin/query_store.kt (P5-26): physics queries and animation from C#.
using System;
using System.Linq;
using Godot;
using Godot.Collections;

public partial class QueryStore : Node2D
{
    private static string Keys(Dictionary hit) => string.Join(",", hit.Keys.Select(k => k.ToString()).OrderBy(k => k, StringComparer.Ordinal));

    public string kotlin_ray(double fromX, double toX, double y)
    {
        var space = GetWorld2D()?.DirectSpaceState;
        if (space == null) return "no-space";
        var query = PhysicsRayQueryParameters2D.Create(new Vector2((float)fromX, (float)y), new Vector2((float)toX, (float)y));
        var hit = space.IntersectRay(query);
        if (hit.Count == 0) return "miss";
        var collider = (hit["collider"].AsGodotObject() as StaticBody2D)?.Name.ToString() ?? "?";
        var position = hit["position"].AsVector2();
        var rid = hit["rid"].AsRid();
        return $"hit={collider} x={(long)position.X} rid={KFormat.B(rid.Id != 0)} keys={Keys(hit)}";
    }

    private static string ColliderNames(Array<Dictionary> hits) =>
        string.Join("+", hits.Select(h => h["collider"].AsGodotObject())
            .Where(o => o != null)
            .Select(o => o is Node2D n ? n.Name.ToString() : o.GetClass())
            .OrderBy(n => n, StringComparer.Ordinal)) is { Length: > 0 } s ? s : "none";

    private static string ColliderNames3D(Array<Dictionary> hits) =>
        string.Join("+", hits.Select(h => h["collider"].AsGodotObject())
            .Where(o => o != null)
            .Select(o => o is StaticBody3D n ? n.Name.ToString() : o.GetClass())
            .OrderBy(n => n, StringComparer.Ordinal)) is { Length: > 0 } s ? s : "none";

    public string kotlin_point(double x, double y)
    {
        var space = GetWorld2D()?.DirectSpaceState;
        if (space == null) return "no-space";
        var query = new PhysicsPointQueryParameters2D { Position = new Vector2((float)x, (float)y) };
        return ColliderNames(space.IntersectPoint(query));
    }

    public string kotlin_shape(double x, double y, double radius, double dx)
    {
        var space = GetWorld2D()?.DirectSpaceState;
        if (space == null) return "no-space";
        var circle = new CircleShape2D { Radius = (float)radius };
        var query = new PhysicsShapeQueryParameters2D
        {
            Shape = circle,
            Transform = new Transform2D(1, 0, 0, 1, (float)x, (float)y),
            Motion = new Vector2((float)dx, 0),
        };
        var overlaps = ColliderNames(space.IntersectShape(query));
        var fractions = space.CastMotion(query);
        var rest = Keys(space.GetRestInfo(query));
        var safe = fractions.Length > 0 ? (long)(fractions[0] * 100) : -1;
        return $"overlaps={overlaps} safe={safe}% rest={rest}";
    }

    // kotlin.math.roundToLong rounds half up, as Math.Floor(x + 0.5) does.
    private static long RoundHalfUp(double v) => (long)Math.Floor(v + 0.5);

    public string kotlin_ray3d(Node3D anchor, double fromX, double toX, double y)
    {
        var space = anchor.GetWorld3D()?.DirectSpaceState;
        if (space == null) return "no-space";
        var query = PhysicsRayQueryParameters3D.Create(new Vector3((float)fromX, (float)y, 0), new Vector3((float)toX, (float)y, 0));
        var hit = space.IntersectRay(query);
        if (hit.Count == 0) return "miss";
        var collider = (hit["collider"].AsGodotObject() as StaticBody3D)?.Name.ToString() ?? "?";
        return $"hit={collider} x={RoundHalfUp(hit["position"].AsVector3().X)}";
    }

    public string kotlin_point3d(Node3D anchor, double x)
    {
        var space = anchor.GetWorld3D()?.DirectSpaceState;
        if (space == null) return "no-space";
        var query = new PhysicsPointQueryParameters3D { Position = new Vector3((float)x, 0, 0) };
        return ColliderNames3D(space.IntersectPoint(query));
    }

    public string kotlin_shape3d(Node3D anchor, double x, double radius, double dx)
    {
        var space = anchor.GetWorld3D()?.DirectSpaceState;
        if (space == null) return "no-space";
        var sphere = new SphereShape3D { Radius = (float)radius };
        var query = new PhysicsShapeQueryParameters3D
        {
            Shape = sphere,
            Transform = new Transform3D(Basis.Identity, new Vector3((float)x, 0, 0)),
            Motion = new Vector3((float)dx, 0, 0),
        };
        var overlaps = ColliderNames3D(space.IntersectShape(query));
        var fractions = space.CastMotion(query);
        var safe = fractions.Length > 0 ? (long)(fractions[0] * 100) : -1;
        return $"overlaps={overlaps} safe={safe}%";
    }

    public string kotlin_play(AnimatedSprite2D sprite)
    {
        sprite.Play("run");
        var count = sprite.SpriteFrames?.GetFrameCount("run") ?? -1;
        return $"playing={KFormat.B(sprite.IsPlaying())} animation={sprite.Animation} frames={count}";
    }

    public long kotlin_frame(AnimatedSprite2D sprite) => sprite.Frame;

    private static AnimationNodeStateMachinePlayback Playback(AnimationTree tree) =>
        tree.Get("parameters/playback").AsGodotObject() as AnimationNodeStateMachinePlayback;

    public string kotlin_anim_state(AnimationTree tree)
    {
        var playback = Playback(tree);
        return playback == null ? "no-playback" : $"current={playback.GetCurrentNode()} playing={KFormat.B(playback.IsPlaying())}";
    }

    public string kotlin_anim_travel(AnimationTree tree, string to)
    {
        var playback = Playback(tree);
        if (playback == null) return "no-playback";
        playback.Travel(to);
        return "path=" + string.Join(">", playback.GetTravelPath().Select(n => n.ToString()));
    }

    public string kotlin_anim_param(AnimationTree tree, string path, double value)
    {
        tree.SetIndexed(path, value);
        return "set=" + KFormat.D(tree.GetIndexed(path).AsDouble());
    }

    public string kotlin_anim_start(AnimationTree tree, string at)
    {
        var playback = Playback(tree);
        if (playback == null) return "no-playback";
        playback.Start(at);
        return "started";
    }

    public string kotlin_state() => "script=QueryStore";
}
