using Godot;
using Godot.Collections;

public partial class NamedAnimationLibrariesReference : Resource
{
    private Dictionary<StringName, AnimationLibrary> _libraries = new();

    [Export]
    public Dictionary<StringName, AnimationLibrary> libraries
    {
        get => Copy(_libraries);
        set => _libraries = Copy(value);
    }

    public Dictionary<StringName, AnimationLibrary> echo_libraries(Dictionary<StringName, AnimationLibrary> input) => Copy(input);

    public void replace_libraries(Dictionary<StringName, AnimationLibrary> input) => libraries = input;

    public bool apply_libraries(AnimationPlayer player)
    {
        var past = new System.Collections.Generic.Dictionary<StringName, AnimationLibrary>();
        foreach (var name in player.GetAnimationLibraryList())
            past[name] = player.GetAnimationLibrary(name);
        var wanted = new System.Collections.Generic.HashSet<ulong>();
        foreach (var (name, library) in past)
        {
            if (!_libraries.ContainsKey(name) && !wanted.Add(library.GetInstanceId()))
                return false;
        }
        var changes = new System.Collections.Generic.List<StringName>();
        foreach (var (name, library) in _libraries)
        {
            if (name.ToString().IndexOfAny(new[] { '/', ':', ',', '[' }) >= 0
                || (library != null && !wanted.Add(library.GetInstanceId())))
                return false;
            past.TryGetValue(name, out var previous);
            if (previous != library)
                changes.Add(name);
        }
        foreach (var name in changes)
        {
            if (past.ContainsKey(name))
                player.RemoveAnimationLibrary(name);
        }
        var added = new System.Collections.Generic.List<StringName>();
        foreach (var name in changes)
        {
            var library = _libraries[name];
            if (library == null)
                continue;
            if (player.AddAnimationLibrary(name, library) != Error.Ok)
            {
                foreach (var installed in added)
                    player.RemoveAnimationLibrary(installed);
                foreach (var restored in changes)
                {
                    if (past.TryGetValue(restored, out var previous))
                        player.AddAnimationLibrary(restored, previous);
                }
                return false;
            }
            added.Add(name);
        }
        return true;
    }

    public bool populate_menu(AnimationPlayer player, PopupMenu menu)
    {
        var clips = new System.Collections.Generic.List<StringName>();
        foreach (var name in player.GetAnimationLibraryList())
        {
            var library = player.GetAnimationLibrary(name);
            if (library == null)
                return false;
            foreach (var clip in library.GetAnimationList())
                clips.Add(name.ToString().Length == 0 ? clip : new StringName($"{name}/{clip}"));
        }
        menu.Clear();
        for (int index = 0; index < clips.Count; index++)
        {
            menu.AddItem(clips[index].ToString(), index);
            menu.SetItemMetadata(index, clips[index]);
        }
        return true;
    }

    public Array<StringName> queued_names(AnimationPlayer player) => player.GetQueue();

    private static Dictionary<StringName, AnimationLibrary> Copy(Dictionary<StringName, AnimationLibrary> source)
    {
        var result = new Dictionary<StringName, AnimationLibrary>();
        foreach (var (name, library) in source)
            result[name] = library;
        return result;
    }
}
