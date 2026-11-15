// C# counterpart of binding/src/scripts/kotlin/fileio_store.kt (P5-330, matrix 1.9 文件与资源).
//
// The measured C# mechanism, pinned to the locked 4.8-beta2 checkout:
//   * ResourceLoader and ResourceSaver are `static partial class` because the dump marks them singletons
//     (modules/mono/editor/bindings_generator.cpp:2183-2184); FileAccess and DirAccess are `partial class : RefCounted`
//     carrying the dump's 26 and 14 static methods next to the instance ones. PackedStringArray maps to `string[]`
//     (INSERT_ARRAY :4986 → INSERT_ARRAY_FULL :4964), where Kotlin answers List<String>.
//   * `ResourceLoader.Load<T>` is HAND-WRITTEN, not generated: Core/Extensions/ResourceLoaderExtensions.cs:25-28 is
//     `(T)(object)Load(path, typeHint, cacheMode)` under `where T : class`, and its own doc names InvalidCastException
//     (:21-23). Kotlin's generated downcast instead asks the engine's class test and answers null
//     (engine-api-stats.kt asPackedSceneOrNull → NodeAccess.isClassOf). kotlin_cast catches the exception so both
//     sides print the same observable — the refusal mechanism is the language difference, not the printed cell.
//   * A failed open is silent in the engine (core/io/file_access.cpp:160-195, core/io/dir_access.cpp:236-248): the
//     reason lands in the static open-error slot, so this driver asks for no refusal at all.
//   * The scripting ResourceLoader/ResourceSaver are the core_bind wrappers (core/core_bind.cpp:78-84 load,
//     :123-131 has_cached/get_cached_ref, :181-183 save); both delegate to ::ResourceLoader/::ResourceSaver.
//     CACHE_MODE_REPLACE keeps the cached instance and copies into it (core/io/resource_loader.cpp:582-594,
//     scene/resources/resource_format_text.cpp:713-717), so kotlin_res_cache measures identity PLUS content.
// Every engine-computed expectation is handed IN by the shared driver from GDScript's own reference file.
using System.Collections.Generic;
using Godot;
using Godot.Collections;

public partial class FileioStore : Node
{
    public string kotlin_state() => "script=FileioStore";

    public string kotlin_text(string dir, string whole, string first, long length, long pos, bool restored, bool eof)
    {
        string path = dir + "/notes.txt";
        var output = FileAccess.Open(path, FileAccess.ModeFlags.Write);
        if (output == null) return "open-write-failed";
        output.StoreLine("alpha");
        output.StoreString("beta");
        output.Close();
        output.Dispose();
        var input = FileAccess.Open(path, FileAccess.ModeFlags.Read);
        if (input == null) return "open-read-failed";
        string line = input.GetLine();
        long at = (long)input.GetPosition();
        long size = (long)input.GetLength();
        string rest = input.GetAsText();
        bool back = (long)input.GetPosition() == at;
        bool end = input.EofReached();
        input.Close();
        input.Dispose();
        return "first=" + KFormat.B(line == first) + " rest=" + KFormat.B(rest == whole)
            + " restored=" + KFormat.B(back == restored)
            + " length=" + KFormat.B(size == length) + " pos=" + KFormat.B(at == pos)
            + " eof=" + KFormat.B(end == eof) + " whole=" + KFormat.B(FileAccess.GetFileAsString(path) == whole);
    }

    public string kotlin_binary(string dir, long v8, long v16, long v32, long v64, double vd, long be,
        bool eofSeek, bool eofRead)
    {
        string path = dir + "/bin.dat";
        var output = FileAccess.Open(path, FileAccess.ModeFlags.Write);
        if (output == null) return "open-write-failed";
        output.Store8(200);
        output.Store16(50000);
        output.Store32(3000000000u);
        output.Store64(9000000000000000000UL);
        output.StoreDouble(0.5);
        output.BigEndian = true;
        output.Store32(305419896u);
        output.Close();
        output.Dispose();
        var input = FileAccess.Open(path, FileAccess.ModeFlags.Read);
        if (input == null) return "open-read-failed";
        long a = input.Get8();
        long b = input.Get16();
        long c = input.Get32();
        long d = (long)input.Get64();
        double e = input.GetDouble();
        input.BigEndian = true;
        long f = input.Get32();
        input.Seek(0);
        long g = input.Get8();
        input.SeekEnd(0);
        bool atEnd = input.EofReached();
        input.Get8();
        bool afterRead = input.EofReached();
        input.Close();
        input.Dispose();
        return "v8=" + KFormat.B(a == v8) + " v16=" + KFormat.B(b == v16) + " v32=" + KFormat.B(c == v32)
            + " v64=" + KFormat.B(d == v64) + " dbl=" + KFormat.B(e == vd) + " be=" + KFormat.B(f == be)
            + " seek=" + KFormat.B(g == v8) + " eof_seek=" + KFormat.B(atEnd == eofSeek)
            + " eof_read=" + KFormat.B(afterRead == eofRead);
    }

    public string kotlin_csv(string dir, string a, string b, string c)
    {
        string path = dir + "/csv.txt";
        var output = FileAccess.Open(path, FileAccess.ModeFlags.Write);
        if (output == null) return "open-write-failed";
        output.StoreCsvLine(new string[] { "a", "b,c", "d\"e" });
        output.Close();
        output.Dispose();
        var input = FileAccess.Open(path, FileAccess.ModeFlags.Read);
        if (input == null) return "open-read-failed";
        string[] fields = input.GetCsvLine();
        input.Close();
        input.Dispose();
        return "size=" + fields.Length + " a=" + KFormat.B(fields[0] == a) + " b=" + KFormat.B(fields[1] == b)
            + " c=" + KFormat.B(fields[2] == c);
    }

    public string kotlin_var(string dir, long k, string s)
    {
        string path = dir + "/var.dat";
        var output = FileAccess.Open(path, FileAccess.ModeFlags.Write);
        if (output == null) return "open-write-failed";
        output.StoreVar(new Dictionary { ["k"] = 7, ["s"] = "v" });
        output.Close();
        output.Dispose();
        var input = FileAccess.Open(path, FileAccess.ModeFlags.Read);
        if (input == null) return "open-read-failed";
        Variant answer = input.GetVar();
        input.Close();
        input.Dispose();
        if (answer.VariantType != Variant.Type.Dictionary) return "not-a-dictionary";
        Dictionary entries = answer.AsGodotDictionary();
        return "dict=true size=" + entries.Count + " k=" + KFormat.B(entries["k"].AsInt64() == k)
            + " s=" + KFormat.B(entries["s"].AsString() == s);
    }

    public string kotlin_hash(string dir, string md5, string sha, long size, string text)
    {
        string path = dir + "/notes.txt";
        return "exists=" + KFormat.B(FileAccess.FileExists(path))
            + " text=" + KFormat.B(FileAccess.GetFileAsString(path) == text)
            + " md5=" + KFormat.B(FileAccess.GetMd5(path) == md5)
            + " sha256=" + KFormat.B(FileAccess.GetSha256(path) == sha)
            + " size=" + KFormat.B((long)FileAccess.GetSize(path) == size);
    }

    public string kotlin_missing(string dir, long fileErr, long dirErr)
    {
        var file = FileAccess.Open(dir + "/absent.txt", FileAccess.ModeFlags.Read);
        long fileCode = (long)FileAccess.GetOpenError();
        if (file != null) file.Dispose();
        var folder = DirAccess.Open(dir + "/absent_dir");
        long dirCode = (long)DirAccess.GetOpenError();
        if (folder != null) folder.Dispose();
        return "file_null=" + KFormat.B(file == null) + " file_err=" + KFormat.B(fileCode == fileErr)
            + " dir_null=" + KFormat.B(folder == null) + " dir_err=" + KFormat.B(dirCode == dirErr);
    }

    public string kotlin_dir(string dir, string files, string dirs, long fileCount, long dirCount, string walk, bool current)
    {
        long made = (long)DirAccess.MakeDirRecursiveAbsolute(dir + "/sub");
        var inner = FileAccess.Open(dir + "/sub/inner.txt", FileAccess.ModeFlags.Write);
        if (inner == null) return "open-inner-failed";
        inner.StoreString("x");
        inner.Close();
        inner.Dispose();
        var handle = DirAccess.Open(dir + "/sub");
        if (handle == null) return "open-dir-failed";
        // `_cisdir` is written only by get_next (drivers/unix/dir_access_unix.cpp:148-187) and starts false
        // (dir_access_unix.h:46), so a freshly opened handle answers false; the driver hands in its own reading.
        bool fresh = handle.CurrentIsDir();
        handle.ListDirBegin();
        var seen = new List<string>();
        string entry = handle.GetNext();
        while (entry != "")
        {
            seen.Add(entry + "=" + KFormat.B(handle.CurrentIsDir()));
            entry = handle.GetNext();
        }
        handle.ListDirEnd();
        string listed = string.Join(",", handle.GetFiles());
        string subdirs = string.Join(",", handle.GetDirectories());
        bool hasInner = handle.FileExists("inner.txt");
        handle.Dispose();
        string staticFiles = string.Join(",", DirAccess.GetFilesAt(dir + "/sub"));
        bool counts = DirAccess.GetFilesAt(dir + "/sub").Length == fileCount
            && DirAccess.GetDirectoriesAt(dir + "/sub").Length == dirCount;
        return "made=" + made + " current=" + KFormat.B(fresh == current)
            + " walk=" + KFormat.B(string.Join(",", seen) == walk) + " files=" + KFormat.B(listed == files)
            + " dirs=" + KFormat.B(subdirs == dirs) + " count=" + KFormat.B(counts) + " inner=" + KFormat.B(hasInner)
            + " static=" + KFormat.B(staticFiles == files)
            + " exists=" + KFormat.B(DirAccess.DirExistsAbsolute(dir + "/sub"));
    }

    public string kotlin_dir_mutate(string dir)
    {
        string source = dir + "/notes.txt";
        string copy = dir + "/copy.txt";
        string renamed = dir + "/renamed.txt";
        long copied = (long)DirAccess.CopyAbsolute(source, copy);
        bool hasCopy = FileAccess.FileExists(copy);
        long moved = (long)DirAccess.RenameAbsolute(copy, renamed);
        bool hasNew = FileAccess.FileExists(renamed);
        bool oldGone = !FileAccess.FileExists(copy);
        long removed = (long)DirAccess.RemoveAbsolute(renamed);
        return "copied=" + copied + " has_copy=" + KFormat.B(hasCopy) + " renamed=" + moved
            + " has_new=" + KFormat.B(hasNew) + " old_gone=" + KFormat.B(oldGone) + " removed=" + removed
            + " gone=" + KFormat.B(!FileAccess.FileExists(renamed)) + " source=" + KFormat.B(FileAccess.FileExists(source));
    }

    public string kotlin_res_save(string dir, string name)
    {
        string path = dir + "/res.tres";
        var source = new Resource();
        source.ResourceName = name;
        long saved = (long)ResourceSaver.Save(source, path);
        bool exists = ResourceLoader.Exists(path);
        var loaded = ResourceLoader.Load(path, "", ResourceLoader.CacheMode.Ignore);
        bool named = loaded != null && loaded.ResourceName == name;
        bool distinct = loaded != null && loaded.GetInstanceId() != source.GetInstanceId();
        if (loaded != null) loaded.Dispose();
        source.Dispose();
        return "saved=" + saved + " exists=" + KFormat.B(exists) + " name=" + KFormat.B(named)
            + " distinct=" + KFormat.B(distinct);
    }

    public string kotlin_res_meta(string dir, string type, long uid, long extCount, long depCount)
    {
        string path = dir + "/res.tres";
        return "type=" + KFormat.B(ResourceLoader.GetResourceType(path) == type)
            + " uid=" + KFormat.B(ResourceLoader.GetResourceUid(path) == uid)
            + " exts=" + KFormat.B(ResourceLoader.GetRecognizedExtensionsForType("Resource").Length == extCount)
            + " deps=" + KFormat.B(ResourceLoader.GetDependencies(path).Length == depCount);
    }

    public string kotlin_res_cache(string dir, string name, bool reuse, bool cached, bool refOk,
        bool replaceId, bool replaceName, bool renamed, bool ignore)
    {
        string path = dir + "/res.tres";
        var a = ResourceLoader.Load(path, "", ResourceLoader.CacheMode.Reuse);
        if (a == null) return "load-a-failed";
        var b = ResourceLoader.Load(path, "", ResourceLoader.CacheMode.Reuse);
        if (b == null) return "load-b-failed";
        bool same = a.GetInstanceId() == b.GetInstanceId();
        bool has = ResourceLoader.HasCached(path);
        var reference = ResourceLoader.GetCachedRef(path);
        bool refSame = reference != null && reference.GetInstanceId() == a.GetInstanceId();
        var source = new Resource();
        source.ResourceName = name;
        long saved = (long)ResourceSaver.Save(source, path);
        var c = ResourceLoader.Load(path, "", ResourceLoader.CacheMode.Replace);
        if (c == null) return "load-c-failed";
        bool keptId = c.GetInstanceId() == a.GetInstanceId();
        bool keptName = c.ResourceName == name;
        bool aRenamed = a.ResourceName == name;
        var d = ResourceLoader.Load(path, "", ResourceLoader.CacheMode.Ignore);
        if (d == null) return "load-d-failed";
        bool bypassed = d.GetInstanceId() != a.GetInstanceId();
        d.Dispose();
        c.Dispose();
        if (reference != null) reference.Dispose();
        source.Dispose();
        b.Dispose();
        a.Dispose();
        return "reuse=" + KFormat.B(same == reuse) + " cached=" + KFormat.B(has == cached)
            + " ref=" + KFormat.B(refSame == refOk) + " replace_id=" + KFormat.B(keptId == replaceId)
            + " replace_name=" + KFormat.B(keptName == replaceName) + " renamed=" + KFormat.B(aRenamed == renamed)
            + " ignore=" + KFormat.B(bypassed == ignore) + " saved=" + saved;
    }

    public string kotlin_cast(string dir)
    {
        string path = dir + "/res.tres";
        var loaded = ResourceLoader.Load(path);
        if (loaded == null) return "load-failed";
        bool refused = false;
        try
        {
            var wrong = ResourceLoader.Load<PackedScene>(path);
            if (wrong != null) wrong.Dispose();
        }
        catch (System.InvalidCastException)
        {
            refused = true;
        }
        var right = ResourceLoader.Load<Resource>(path);
        string answer = "null=" + KFormat.B(refused) + " right=" + KFormat.B(right != null);
        if (right != null) right.Dispose();
        loaded.Dispose();
        return answer;
    }
}