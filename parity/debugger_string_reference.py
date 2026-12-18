"""Check lowered string queries with Godot.Expression in the official .NET runtime."""
import argparse
import json
import shutil
import tempfile
from pathlib import Path
from csharp_reference import WORK, SOURCE, DOTNET, dotnet_env, run
from debugger_string_watches import EXTRA, ARITHMETIC, STRING_SUMS, MIXED

def reference_answers():
    return [value for command, value in EXTRA if command != "p hits" and value not in ("", "<null>")]


REFERENCE = r'''
using Godot;

public partial class WatchReference : Node
{
    public override void _Ready()
    {
        string[] queries = {
            "note.substr(0, times)", "note.substr(6, times).to_upper()", "note.substr(6).length()",
            "note.find(\"note\", 1)", "note.begins_with(\"local\")", "note.ends_with(\"missing\")",
            "note.find(\"?.\")", "note.find(\",)\")", "note.find(\"\\\"\")",
            "note.left(times).right(2)", "note.substr(0, 1).find('l')",
            "note.contains(\"cal-\")", "note.rfind(\"o\")", "note.findn(\"LO\", 0)",
            "note.rfindn(\"O\", 5)", "note.find(\"note\", times)", "note.substr(times, 2).to_upper()",
            "note.substr(0, -1)", "note.substr(0, 1)" + string.Concat(System.Linq.Enumerable.Repeat(".to_lower()", 63)),
        };
        using var inputs = new Godot.Collections.Array { "local-note", 4 };
        foreach (var query in queries)
        {
            using var expression = new Expression();
            if (expression.Parse(query, new string[] { "note", "times" }) != Error.Ok)
            {
                GetTree().Quit(1);
                return;
            }
            using var result = expression.Execute(inputs, this, false, true);
            if (expression.HasExecuteFailed())
            {
                GetTree().Quit(2);
                return;
            }
            GD.Print("WATCH_CS ", GD.VarToStr(result).Trim('"'));
        }
        GetTree().Quit();
    }
}
'''


def verify(out):
    queries = [q.removeprefix("p ").replace("?.", ".").replace("$2", "times").replace("$1", "note") for q, _ in ARITHMETIC + MIXED]
    queries += [q.removeprefix("p ").replace("?.", ".", 1).replace("$1", "note") for q, _ in STRING_SUMS]
    extra = "".join("            " + json.dumps(q, ensure_ascii=False) + ",\n" for q in queries)
    program = REFERENCE.replace("        };", extra + "        };", 1)
    run_reference(out, program, reference_answers() + [v for _, v in ARITHMETIC + MIXED + STRING_SUMS])


def run_reference(out, program, expected):
    out.mkdir(parents=True, exist_ok=True)
    env = dotnet_env()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copy2(SOURCE / "CSharpReference.csproj", root)
        shutil.copy2(WORK / "project/nuget.config", root)
        (root / "project.godot").write_text('config_version=5\n[application]\nconfig/name="Watch"\n[dotnet]\nproject/assembly_name="CSharpReference"\n')
        (root / "WatchReference.cs").write_text(program)
        (root / "main.tscn").write_text('[gd_scene format=3]\n[ext_resource type="Script" path="res://WatchReference.cs" id="1"]\n[node name="Probe" type="Node"]\nscript = ExtResource("1")\n')
        if run([DOTNET, "build"], out / "build.log", cwd=root, env=env)[0]:
            raise RuntimeError("Managed probe build failed")
        engine = WORK / "editor/Godot_mono.app/Contents/MacOS/Godot"
        rc, text, _ = run([engine, "--headless", "--path", root, "--quit-after", "120", "res://main.tscn"],
                          out / "reference.log", env=env, timeout=60)
        values = [s.removeprefix("WATCH_CS ") for s in text.splitlines() if s.startswith("WATCH_CS ")]
        if rc or "4.8.stable.mono.official.6b1d9928d" not in text or "ERROR:" in text or "leaked" in text or values != expected:
            raise RuntimeError(values)
        print("Official .NET Expression matched", len(values))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    verify(parser.parse_args().out.resolve())
