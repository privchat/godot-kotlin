// C# counterpart of binding/src/scripts/kotlin/level_store.kt (P2-13, P2-17, P5-5): game paths through the engine API.
using System.Linq;
using Godot;

public partial class LevelStore : Node
{
    private long buttonPresses;
    private Node room;

    public string kotlin_save_load(string name)
    {
        var source = new Resource { ResourceName = name };
        const string path = "user://kotlin_level_save.tres";
        var saved = ResourceSaver.Save(source, path);
        var loaded = ResourceLoader.Load(path, "", ResourceLoader.CacheMode.Ignore);
        // `owns`: the Kotlin wrapper reports that it holds one reference to the loaded resource (its P2-3 owner rule).
        // A C# wrapper of a RefCounted always holds one; the answer is that fact, asked of the object itself.
        return "saved=" + (int)saved + " name=" + loaded?.ResourceName + " distinct=" +
            KFormat.B(loaded != null && loaded.GetInstanceId() != source.GetInstanceId()) + " owns=" + KFormat.B(loaded is RefCounted);
    }

    public string kotlin_input()
    {
        Input.ActionPress("ui_accept");
        var pressed = Input.IsActionPressed("ui_accept");
        Input.ActionRelease("ui_accept");
        var released = !Input.IsActionPressed("ui_accept");
        bool Key(bool down)
        {
            var e = new InputEventKey { Keycode = Godot.Key.A, Pressed = down };
            Input.ParseInputEvent(e);
            Input.FlushBufferedEvents();
            return Input.IsKeyPressed(Godot.Key.A);
        }
        var keyDown = Key(true);
        var keyUp = !Key(false);
        return "action=" + KFormat.B(pressed) + "/" + KFormat.B(released) + " key=" + KFormat.B(keyDown) + "/" + KFormat.B(keyUp);
    }

    public string kotlin_play(Node player, string animation)
    {
        var anim = (AnimationPlayer)player;
        anim.Play(animation);
        return "playing=" + KFormat.B(anim.IsPlaying()) + " current=" + anim.CurrentAnimation;
    }

    public string kotlin_audio(Node player)
    {
        var audio = (AudioStreamPlayer)player;
        audio.Play();
        return "playing=" + KFormat.B(audio.Playing);
    }

    public long kotlin_click(Node button, Vector2 at)
    {
        button.Connect(BaseButton.SignalName.Pressed, Callable.From(() => buttonPresses += 1));
        var viewport = button.GetViewport();
        if (viewport == null) return -1;
        foreach (var down in new[] { true, false })
        {
            var e = new InputEventMouseButton { ButtonIndex = MouseButton.Left, Position = at, Pressed = down };
            if (down) e.ButtonMask = MouseButtonMask.Left;
            viewport.PushInput(e, true);
        }
        return buttonPresses;
    }

    public string kotlin_enter_room(Node parent, string path)
    {
        room?.QueueFree();
        var packed = ResourceLoader.Load<PackedScene>(path);
        if (packed == null) return "load failed";
        var instance = packed.Instantiate();
        if (instance == null) return "instantiate failed";
        parent.AddChild(instance);
        room = instance;
        return "room=" + instance.Name + " children=" + instance.GetChildCount();
    }

    public string kotlin_joypad()
    {
        var button = new InputEventJoypadButton { Device = 0, ButtonIndex = JoyButton.A, Pressed = true };
        Input.ParseInputEvent(button);
        Input.FlushBufferedEvents();
        var motion = new InputEventJoypadMotion { Device = 0, Axis = JoyAxis.LeftX, AxisValue = -0.5f };
        Input.ParseInputEvent(motion);
        Input.FlushBufferedEvents();
        return "button=" + KFormat.B(Input.IsJoyButtonPressed(0, JoyButton.A)) + " axis=" + KFormat.D(Input.GetJoyAxis(0, JoyAxis.LeftX));
    }

    public long kotlin_touch(Node target, Vector2 at, bool down)
    {
        var viewport = target.GetViewport();
        if (viewport == null) return -1;
        viewport.PushInput(new InputEventScreenTouch { Index = 0, Position = at, Pressed = down }, true);
        return buttonPresses;
    }

    public string kotlin_ui(Node parent)
    {
        var box = new VBoxContainer { Name = "Form" };
        parent.AddChild(box);
        var bar = new ProgressBar { Name = "Health" };
        box.AddChild(bar);
        bar.MaxValue = 200.0;
        bar.Value = 50.0;
        var field = new LineEdit { Name = "Name" };
        box.AddChild(field);
        field.Text = "kotlin";
        var check = new CheckBox { Name = "Ready" };
        box.AddChild(check);
        check.ButtonPressed = true;
        var swatch = new ColorRect { Name = "Swatch" };
        box.AddChild(swatch);
        swatch.Color = new Color(0.0f, 0.5f, 1.0f);
        swatch.CustomMinimumSize = new Vector2(10, 12);
        return "ratio=" + KFormat.D(bar.Value / bar.MaxValue) + " text=" + field.Text + " checked=" + KFormat.B(check.ButtonPressed) +
            " color=" + KFormat.Color(swatch.Color) + " children=" + box.GetChildCount();
    }

    public string kotlin_singletons() =>
        "name=" + ProjectSettings.GetSetting("application/config/name") + " buses_ok=" + KFormat.B(AudioServer.BusCount >= 1) +
        " display=" + DisplayServer.GetName();

    public string kotlin_state() => $"script=LevelStore presses={buttonPresses}";

    public string kotlin_files(string dir)
    {
        var made = DirAccess.MakeDirRecursiveAbsolute(dir);
        var path = dir + "/notes.txt";
        using (var output = FileAccess.Open(path, FileAccess.ModeFlags.Write))
        {
            if (output == null) return "open-write-failed error=" + FileAccess.GetOpenError();
            output.StoreLine("alpha");
            output.StoreString("beta");
            output.Close();
        }
        var whole = FileAccess.GetFileAsString(path);
        string first;
        ulong length;
        using (var input = FileAccess.Open(path, FileAccess.ModeFlags.Read))
        {
            if (input == null) return "open-read-failed";
            first = input.GetLine();
            length = input.GetLength();
            input.Close();
        }
        var listed = KFormat.List(DirAccess.GetFilesAt(dir));
        var existed = FileAccess.FileExists(path);
        var removed = DirAccess.RemoveAbsolute(path);
        var gone = !FileAccess.FileExists(path);
        return $"made={(int)made} text=" + whole.Replace("\n", "|") + $" first={first} length={length} listed={listed} " +
            $"existed={KFormat.B(existed)} removed={(int)removed} gone={KFormat.B(gone)}";
    }
}
