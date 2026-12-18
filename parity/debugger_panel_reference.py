"""Compare the actual editor Evaluator rows with explicit Godot .NET base objects."""
import json
from pathlib import Path
import sys

from debugger_string_reference import run_reference

PROGRAM = r'''
using Godot;

public partial class WatchReference : Node
{
    [Export] public long hits { get; set; }
    [Export] public string label { get; set; } = "breakstore";

    private bool Inspect(bool outer)
    {
        string[] names = outer ? new[] { "note", "times" } : new[] { "value" };
        using var values = new Godot.Collections.Array();
        if (outer) values.Add("headless");
        values.Add(4L);
        string[] queries = outer ?
            new[] { "note.substr(0, times - 1)", "times * 2", "hits", "self.hits + 1", "self.label" } :
            new[] { "value + 1", "hits", "self.hits + 1", "self.label" };
        foreach (string query in queries)
        {
            using var expression = new Expression();
            if (expression.Parse(query, names) != Error.Ok) return false;
            using var result = expression.Execute(values, this, false, false);
            if (expression.HasExecuteFailed()) return false;
            using var pair = new Godot.Collections.Array { query, result };
            GD.Print("WATCH_CS ", Json.Stringify(pair));
        }
        return true;
    }

    public override void _Ready()
    {
        var inner = new WatchReference { hits = 12, label = "nested" };
        bool ok = Inspect(true);
        hits += 4;
        ok = ok && inner.Inspect(false) && Inspect(true) && hits == 4 && inner.hits == 12;
        inner.Free();
        GetTree().Quit(ok ? 0 : 1);
    }
}
'''


def results(log):
    return [json.loads(line.split(" result=", 1)[1]) for line in log.splitlines()
            if line.startswith("HEADLESS_EVALUATOR play=1 ")]


if __name__ == "__main__":
    editor = Path(sys.argv[1]).read_text()
    rows = results(editor)
    if "HEADLESS_BREAKPOINT_RESULT failures=0" not in editor or len(rows) != 14:
        raise ValueError("Incomplete editor run")
    run_reference(Path(sys.argv[2]), PROGRAM, [json.dumps(r, separators=(",", ":")) for r in rows])
