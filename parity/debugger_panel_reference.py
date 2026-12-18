"""Compare the actual editor Evaluator rows with explicit Godot .NET base objects."""
import argparse
import json
from pathlib import Path

from debugger_string_reference import run_reference

PROGRAM = r'''
using Godot;

public partial class WatchReference : Node
{
    public partial class Owner : OWNER_BASE
    {
        [Export] public long hits { get; set; }
        [Export] public string label { get; set; } = "breakstore";
        public string kotlin_inner(long value) { hits += value; return $"inner:{value}"; }
        public string kotlin_state() => $"script=BreakStore label={label} hits={hits}";
    }

    private static bool Inspect(Owner target, bool outer, bool mutate = false)
    {
        string[] names = outer ? new[] { "note", "times" } : new[] { "value" };
        using var values = new Godot.Collections.Array();
        if (outer) values.Add("headless");
        values.Add(4L);
        string[] queries = outer ?
            new[] { "note.substr(0, times - 1)", "times * 2", "hits", "self.hits + 1", "self.label" } :
            new[] { "value + 1", "hits", "self.hits + 1", "self.label" };
        if (mutate)
            queries = new[] { "self.kotlin_inner(3)", "self.hits", "self.kotlin_state()",
                              "self.kotlin_inner(-3)", "self.hits" };
        foreach (string query in queries)
        {
            using var expression = new Expression();
            if (expression.Parse(query, names) != Error.Ok) return false;
            using var result = expression.Execute(values, target, false, false);
            if (expression.HasExecuteFailed()) return false;
            using var pair = new Godot.Collections.Array { query, result };
            GD.Print("WATCH_CS ", Json.Stringify(pair));
        }
        return true;
    }

    public override void _Ready()
    {
        var caller = new Owner();
        var inner = new Owner { hits = 12, label = "nested" };
        bool ok = Inspect(caller, true);
        caller.hits += 4;
        ok = ok && Inspect(inner, false) && Inspect(caller, true) && caller.hits == 4 && inner.hits == 12;
        inner.RELEASE_OWNER();
        caller.RELEASE_OWNER();
        if (REPLAY)
        {
            var next = new Owner();
            ok = ok && Inspect(next, true) && Inspect(next, true, true) && next.hits == 0;
            next.RELEASE_OWNER();
        }
        GetTree().Quit(ok ? 0 : 1);
    }
}
'''


def results(log, replay=False):
    return [json.loads(line.split(" result=", 1)[1]) for line in log.splitlines()
            if line.startswith("HEADLESS_EVALUATOR " if replay else "HEADLESS_EVALUATOR play=1 ")]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("editor", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--owner", choices=("Object", "RefCounted", "Node"))
    args = parser.parse_args()
    editor = args.editor.read_text()
    rows = results(editor, args.owner is not None)
    if "HEADLESS_BREAKPOINT_RESULT failures=0" not in editor or len(rows) != (24 if args.owner else 14):
        raise ValueError("Incomplete editor run")
    if args.owner and editor.count(f', "{args.owner}", true] active=false frames_after=[]') != 3:
        raise ValueError("Wrong owner or incomplete cleanup")
    base = "GodotObject" if args.owner == "Object" else args.owner or "Node"
    program = (PROGRAM.replace("OWNER_BASE", base)
               .replace("RELEASE_OWNER", "Dispose" if base == "RefCounted" else "Free")
               .replace("REPLAY", "true" if args.owner else "false"))
    run_reference(args.out, program, [json.dumps(r, separators=(",", ":")) for r in rows])
