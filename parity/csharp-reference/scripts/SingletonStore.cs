// C# counterpart of binding/src/scripts/kotlin/singleton_store.kt (P5-328, matrix 1.14 单例).
//
// The measured C# mechanism, pinned to the locked 4.8-beta2 checkout (modules/mono/editor/bindings_generator.cpp):
//   * a singleton becomes `static partial class` (:2183-2184) AND a separate instance type whose name carries the
//     "Instance" suffix (:90, :4443-4453 — constants and enums are cleared from the instance type and kept on the
//     static one at :1017-1018/:1314-1315). The static surface reaches the engine through
//     `public static <T> Singleton => singleton ??= (<T>)EngineGetSingleton("<Name>")` (:2316-2334).
//   * `is_singleton` comes from the engine's own registry at generation time (:3896) and makes the type
//     non-instantiable (:3897). `EditorInterface` is the ONLY compat singleton demoted back to a normal class
//     (:3911-3914, :5202-5204), and GodotSharp skips API_EDITOR classes entirely (:1795-1797).
// Kotlin instead generates one `object` per singleton holding the real engine id (NodeAccess.kt:12-16). Both
// shapes are measured against GDScript's own singleton globals, which the driver hands in as the expected values.
using Godot;
using System.Collections.Generic;

public partial class SingletonStore : Node
{
    public string kotlin_state() => "script=SingletonStore";

    public string kotlin_list()
    {
        // PackedStringArray maps to `string[]`, not a collection: INSERT_ARRAY(PackedStringArray, …, string) at
        // bindings_generator.cpp:4986 sets itype.proxy_name = #m_proxy_t "[]" through INSERT_ARRAY_FULL (:4964).
        var names = Engine.GetSingletonList();
        return "size=" + names.Length
            + " editor=" + KFormat.B(Engine.HasSingleton("EditorInterface"))
            + " java=" + KFormat.B(Engine.HasSingleton("JavaClassWrapper"))
            + " gdsp=" + KFormat.B(Engine.HasSingleton("GDScriptLanguageProtocol"));
    }

    public string kotlin_id(long engineId, long osId, long projectId) =>
        "engine=" + KFormat.B((long)Engine.Singleton.GetInstanceId() == engineId)
        + " os=" + KFormat.B((long)OS.Singleton.GetInstanceId() == osId)
        + " project=" + KFormat.B((long)ProjectSettings.Singleton.GetInstanceId() == projectId);

    public string kotlin_engine(double expected)
    {
        double before = Engine.TimeScale;
        Engine.TimeScale = expected;
        double read = Engine.TimeScale;
        Engine.TimeScale = before;
        double after = Engine.TimeScale;
        return "wrote=" + KFormat.B(read == expected) + " restored=" + KFormat.B(after == before)
            + " editor=" + KFormat.B(Engine.IsEditorHint());
    }

    public string kotlin_os(string expectedName) =>
        "name=" + KFormat.B(OS.GetName() == expectedName) + " feature=" + KFormat.B(OS.HasFeature("macos"));

    public string kotlin_project(string expectedGlobal, string expectedName)
    {
        string global = ProjectSettings.GlobalizePath("res://");
        string name = ProjectSettings.GetSetting("application/config/name").AsString();
        return "global=" + KFormat.B(global == expectedGlobal)
            + " name=" + KFormat.B(name == expectedName)
            + " has=" + KFormat.B(ProjectSettings.HasSetting("application/config/name"))
            + " absent=" + KFormat.B(ProjectSettings.HasSetting("kotlin/no_such_setting"));
    }

    public string kotlin_time()
    {
        long first = (long)Time.GetTicksMsec();
        OS.DelayMsec(3);
        long second = (long)Time.GetTicksMsec();
        return "positive=" + KFormat.B(first > 0) + " advanced=" + KFormat.B(second > first);
    }

    public string kotlin_servers(long expectedBuses, string expectedDisplay, string expectedLocale) =>
        "buses=" + KFormat.B(AudioServer.BusCount == expectedBuses)
        + " display=" + KFormat.B(DisplayServer.GetName() == expectedDisplay)
        + " locale=" + KFormat.B(TranslationServer.GetLocale() == expectedLocale);

    public string kotlin_utility(long invalidUid, bool expectedAction)
    {
        var square = new Vector2[]
        {
            new Vector2(0, 0), new Vector2(4, 0), new Vector2(4, 4), new Vector2(0, 4),
        };
        bool b64 = Marshalls.Base64ToUtf8(Marshalls.Utf8ToBase64("singleton")) == "singleton";
        // The generated type is ResourceUid, not ResourceUID: bindings_generator.cpp:3893 names every object type with
        // pascal_to_pascal_case (naming_utils.cpp:145-190), whose part override {"ID","Id"} (:69) rewrites the acronym.
        bool uid = ResourceUid.TextToId("uid://not_a_real_uid") == invalidUid;
        bool klass = ClassDB.ClassExists("Node") && !ClassDB.ClassExists("NoSuchKotlinClass");
        bool geo = Geometry2D.IsPointInPolygon(new Vector2(1, 1), square)
            && !Geometry2D.IsPointInPolygon(new Vector2(9, 1), square);
        bool action = InputMap.HasAction("ui_accept") == expectedAction
            && !InputMap.HasAction("kotlin_no_such_action");
        return "b64=" + KFormat.B(b64) + " uid=" + KFormat.B(uid) + " class=" + KFormat.B(klass)
            + " geo=" + KFormat.B(geo) + " action=" + KFormat.B(action);
    }

    public string kotlin_version()
    {
        var info = Engine.GetVersionInfo();
        var keys = new List<string>();
        foreach (var key in info.Keys) keys.Add(key.ToString());
        keys.Sort();
        return "keys=" + keys.Count
            + " string=" + info["string"].AsString()
            + " major=" + info["major"].AsInt32()
            + " status=" + info["status"].AsString();
    }
}