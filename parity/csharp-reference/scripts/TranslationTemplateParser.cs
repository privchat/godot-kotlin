using Godot;
using Godot.Collections;
using System;
using System.IO;

[Tool]
public partial class TranslationTemplateParser : EditorTranslationParserPlugin
{
    public override string[] _GetRecognizedExtensions()
    {
        Note("tr:extensions");
        return ["ktr"];
    }

    public override Array<string[]> _ParseFile(string path)
    {
        using var source = new StringReader(Godot.FileAccess.GetFileAsString(path));
        var entries = new Array<string[]>();
        while (source.ReadLine() is { } line)
        {
            if (string.IsNullOrWhiteSpace(line))
                continue;

            var fields = line.Split('|');
            var entry = new string[4];
            for (int index = 0; index < entry.Length; index++)
                entry[index] = index < fields.Length ? fields[index] : "";
            entries.Add(entry);
        }

        Note($"tr:parse:{path} entries={entries.Count}");
        return entries;
    }

    public override Array<string[]> _CustomizeStrings(Array<string[]> strings)
    {
        Note($"tr:customize given={strings.Count}");
        var result = new Array<string[]>();
        foreach (var row in strings)
        {
            if (row.Length > 0 && row[0] == "drop-all")
            {
                Note("tr:customize dropped all");
                return new Array<string[]>();
            }

            var entry = (string[])row.Clone();
            if (entry.Length > 0 && entry[0] == "bye-kotlin")
                entry[0] = "BYE-KOTLIN";
            result.Add(entry);
        }
        result.Add(["from-customize", "", "", "added by _customize_strings"]);
        return result;
    }

    private static void Note(string message)
    {
        if (System.Environment.GetEnvironmentVariable("GODOT_KOTLIN_PIPELINE_LOG") is { Length: > 0 } path)
            File.AppendAllText(path, message + "\n");
    }
}
