// P5-330 — the Kotlin side of the matrix 1.9 file/resource parity cell. The shared driver fileio_probe.gd loads
// this class exactly where the official .NET reference project loads FileioStore.cs.
//
// The generation shapes differ and the driver measures the behaviour, not the shape:
//  * C# emits ResourceLoader/ResourceSaver as `static partial class` because the dump marks them singletons
//    (modules/mono/editor/bindings_generator.cpp:2183-2184), and FileAccess/DirAccess as `partial class : RefCounted`
//    carrying the dump's 26/14 static methods alongside the instance ones. Kotlin emits the same split as an
//    `object : GodotObject()` for the two singletons and a `companion object` whose statics take an explicit
//    `owner: GodotScript` first parameter, because a RefCounted handout needs somewhere to register its lease
//    (engine-fileaccess.kt `open`, EngineCall.ownedRef).
//  * C# `ResourceLoader.Load<T>` is HAND-WRITTEN, not generated: Core/Extensions/ResourceLoaderExtensions.cs:25-28
//    is `(T)(object)Load(path, typeHint, cacheMode)` under `where T : class`, and its own doc names
//    InvalidCastException (:21-23). Kotlin has no generic load — `load` answers `Resource?` and the generated
//    downcast asks the engine's own class test (engine-api-stats.kt `asPackedSceneOrNull` → NodeAccess.isClassOf).
//    FIO_CAST measures that both refuse the wrong type and accept the right one; the mechanism is the difference.
//
// Every engine-computed expectation is handed IN by the driver from GDScript's own reference file, so no cell
// embeds a formula the two languages could evaluate differently. Nothing prints an absolute path, a uid literal
// or a project name: `user://` roots differ between the two projects.
package test.project

import godot.api.*
import godot.scripting.Godot
import godot.scripting.GodotScript

class FileioStore : GodotScript() {
    fun kotlin_state(): String = "script=FileioStore"

    private fun ok(error: GodotError): Long = error.value

    /**
     * Write two lines, read them back three ways, and compare with the driver's own reference file. get_as_text
     * seeks to 0, reads the whole file and restores the position (core/io/file_access.cpp:537-546), so the answer
     * after one getLine is the WHOLE text, not the tail; eof_reached is feof(f)
     * (drivers/unix/file_access_unix.cpp:294-296), which no seek sets.
     */
    fun kotlin_text(dir: String, whole: String, first: String, length: Long, pos: Long, restored: Boolean,
        eof: Boolean): String {
        val path = "$dir/notes.txt"
        val out = FileAccess.open(this, path, FileAccess.ModeFlags.WRITE) ?: return "open-write-failed"
        out.storeLine("alpha")
        out.storeString("beta")
        out.close()
        out.release()
        val input = FileAccess.open(this, path, FileAccess.ModeFlags.READ) ?: return "open-read-failed"
        val line = input.getLine()
        val at = input.getPosition()
        val size = input.getLength()
        val rest = input.getAsText()
        val back = input.getPosition() == at
        val end = input.eofReached()
        input.close()
        input.release()
        return "first=" + (line == first) + " rest=" + (rest == whole) + " restored=" + (back == restored) +
            " length=" + (size == length) + " pos=" + (at == pos) + " eof=" + (end == eof) +
            " whole=" + (FileAccess.getFileAsString(path) == whole)
    }

    /**
     * Integer and floating point stores, both byte orders, seek and the two faces of end-of-file. seek_end is
     * fseeko(SEEK_END) (drivers/unix/file_access_unix.cpp:262-268), which CLEARS the feof indicator, so only a read
     * attempt past the end sets it.
     */
    fun kotlin_binary(dir: String, v8: Long, v16: Long, v32: Long, v64: Long, vd: Double, be: Long,
        eofSeek: Boolean, eofRead: Boolean): String {
        val path = "$dir/bin.dat"
        val out = FileAccess.open(this, path, FileAccess.ModeFlags.WRITE) ?: return "open-write-failed"
        out.store8(200L)
        out.store16(50000L)
        out.store32(3000000000L)
        out.store64(9000000000000000000L)
        out.storeDouble(0.5)
        out.bigEndian = true
        out.store32(305419896L)
        out.close()
        out.release()
        val input = FileAccess.open(this, path, FileAccess.ModeFlags.READ) ?: return "open-read-failed"
        val a = input.get8()
        val b = input.get16()
        val c = input.get32()
        val d = input.get64()
        val e = input.getDouble()
        input.bigEndian = true
        val f = input.get32()
        input.seek(0L)
        val g = input.get8()
        input.seekEnd(0L)
        val atEnd = input.eofReached()
        input.get8()
        val afterRead = input.eofReached()
        input.close()
        input.release()
        return "v8=" + (a == v8) + " v16=" + (b == v16) + " v32=" + (c == v32) + " v64=" + (d == v64) +
            " dbl=" + (e == vd) + " be=" + (f == be) + " seek=" + (g == v8) +
            " eof_seek=" + (atEnd == eofSeek) + " eof_read=" + (afterRead == eofRead)
    }

    /** A CSV line whose fields contain the delimiter and a quote. */
    fun kotlin_csv(dir: String, a: String, b: String, c: String): String {
        val path = "$dir/csv.txt"
        val out = FileAccess.open(this, path, FileAccess.ModeFlags.WRITE) ?: return "open-write-failed"
        out.storeCsvLine(listOf("a", "b,c", "d\"e"))
        out.close()
        out.release()
        val input = FileAccess.open(this, path, FileAccess.ModeFlags.READ) ?: return "open-read-failed"
        val fields = input.getCsvLine()
        input.close()
        input.release()
        return "size=" + fields.size + " a=" + (fields[0] == a) + " b=" + (fields[1] == b) + " c=" + (fields[2] == c)
    }

    /** A Dictionary through the Variant store, read back without objects. */
    fun kotlin_var(dir: String, k: Long, s: String): String {
        val path = "$dir/var.dat"
        val out = FileAccess.open(this, path, FileAccess.ModeFlags.WRITE) ?: return "open-write-failed"
        out.storeVar(mapOf("k" to 7L, "s" to "v"))
        out.close()
        out.release()
        val input = FileAccess.open(this, path, FileAccess.ModeFlags.READ) ?: return "open-read-failed"
        val answer = input.getVar()
        input.close()
        input.release()
        val entries = answer as? Map<*, *> ?: return "not-a-dictionary"
        return "dict=true size=" + entries.size + " k=" + (entries["k"] == k) + " s=" + (entries["s"] == s)
    }

    /** The static whole-file helpers, against the digests GDScript computed for the same bytes. */
    fun kotlin_hash(dir: String, md5: String, sha: String, size: Long, text: String): String {
        val path = "$dir/notes.txt"
        return "exists=" + FileAccess.fileExists(path) + " text=" + (FileAccess.getFileAsString(path) == text) +
            " md5=" + (FileAccess.getMd5(path) == md5) + " sha256=" + (FileAccess.getSha256(path) == sha) +
            " size=" + (FileAccess.getSize(path) == size)
    }

    /** A failed open answers null in both languages and leaves the reason in the static open-error slot. */
    fun kotlin_missing(dir: String, fileErr: Long, dirErr: Long): String {
        val file = FileAccess.open(this, "$dir/absent.txt", FileAccess.ModeFlags.READ)
        val fileCode = ok(FileAccess.getOpenError())
        file?.release()
        val folder = DirAccess.open(this, "$dir/absent_dir")
        val dirCode = ok(DirAccess.getOpenError())
        folder?.release()
        return "file_null=" + (file == null) + " file_err=" + (fileCode == fileErr) +
            " dir_null=" + (folder == null) + " dir_err=" + (dirCode == dirErr)
    }

    /** Make a subtree, walk it by hand and through the listing helpers, against the driver's own walk of its twin. */
    fun kotlin_dir(dir: String, files: String, dirs: String, fileCount: Long, dirCount: Long, walk: String,
        current: Boolean): String {
        val made = ok(DirAccess.makeDirRecursiveAbsolute("$dir/sub"))
        val inner = FileAccess.open(this, "$dir/sub/inner.txt", FileAccess.ModeFlags.WRITE) ?: return "open-inner-failed"
        inner.storeString("x")
        inner.close()
        inner.release()
        val handle = DirAccess.open(this, "$dir/sub") ?: return "open-dir-failed"
        // `_cisdir` is written only by get_next (drivers/unix/dir_access_unix.cpp:148-187) and starts false
        // (dir_access_unix.h:46), so a freshly opened handle answers false; the driver hands in its own reading.
        val fresh = handle.currentIsDir()
        handle.listDirBegin()
        val seen = mutableListOf<String>()
        var entry = handle.getNext()
        while (entry.isNotEmpty()) {
            seen.add(entry + "=" + handle.currentIsDir())
            entry = handle.getNext()
        }
        handle.listDirEnd()
        val listed = handle.getFiles().joinToString(",")
        val subdirs = handle.getDirectories().joinToString(",")
        val hasInner = handle.fileExists("inner.txt")
        handle.release()
        val staticFiles = DirAccess.getFilesAt("$dir/sub").joinToString(",")
        val counts = DirAccess.getFilesAt("$dir/sub").size.toLong() == fileCount &&
            DirAccess.getDirectoriesAt("$dir/sub").size.toLong() == dirCount
        return "made=$made current=" + (fresh == current) + " walk=" + (seen.joinToString(",") == walk) +
            " files=" + (listed == files) + " dirs=" + (subdirs == dirs) + " count=$counts inner=$hasInner" +
            " static=" + (staticFiles == files) + " exists=" + DirAccess.dirExistsAbsolute("$dir/sub")
    }

    /** Copy, rename and remove through the static absolute helpers. */
    fun kotlin_dir_mutate(dir: String): String {
        val source = "$dir/notes.txt"
        val copy = "$dir/copy.txt"
        val renamed = "$dir/renamed.txt"
        val copied = ok(DirAccess.copyAbsolute(source, copy))
        val hasCopy = FileAccess.fileExists(copy)
        val moved = ok(DirAccess.renameAbsolute(copy, renamed))
        val hasNew = FileAccess.fileExists(renamed)
        val oldGone = !FileAccess.fileExists(copy)
        val removed = ok(DirAccess.removeAbsolute(renamed))
        return "copied=$copied has_copy=$hasCopy renamed=$moved has_new=$hasNew old_gone=$oldGone" +
            " removed=$removed gone=" + !FileAccess.fileExists(renamed) + " source=" + FileAccess.fileExists(source)
    }

    /** Save a Resource, then load it back bypassing the cache: a different engine object with the same name. */
    fun kotlin_res_save(dir: String, name: String): String {
        val path = "$dir/res.tres"
        val held = Godot.instantiateRef("Resource", this)
        val source = held.asResource()
        source.resourceName = name
        val saved = ok(ResourceSaver.save(source, path))
        val exists = ResourceLoader.exists(path)
        val loaded = ResourceLoader.load(this, path, "", ResourceLoader.CacheMode.IGNORE)
        val named = loaded?.resourceName == name
        val distinct = loaded != null && loaded.instanceId != source.instanceId
        loaded?.release()
        held.release()
        return "saved=$saved exists=$exists name=$named distinct=$distinct"
    }

    /** Type, uid and extension/dependency counts, all read by the driver from the file just saved. */
    fun kotlin_res_meta(dir: String, type: String, uid: Long, extCount: Long, depCount: Long): String {
        val path = "$dir/res.tres"
        return "type=" + (ResourceLoader.getResourceType(path) == type) +
            " uid=" + (ResourceLoader.getResourceUid(path) == uid) +
            " exts=" + (ResourceLoader.getRecognizedExtensionsForType("Resource").size.toLong() == extCount) +
            " deps=" + (ResourceLoader.getDependencies(path).size.toLong() == depCount)
    }

    /**
     * Cache modes by engine object identity. The scripting entry points are the core_bind wrappers
     * (core/core_bind.cpp:78-84 load, :123-131 has_cached/get_cached_ref, :181-183 save), which delegate to
     * ::ResourceLoader/::ResourceSaver. REPLACE does NOT mint a new object: the text loader reuses the cached
     * instance and resets it (scene/resources/resource_format_text.cpp:713-717) and ResourceLoader keeps the old one
     * and copies into it (core/io/resource_loader.cpp:582-594 -> Resource::copy_from, core/io/resource.cpp:234-261,
     * every STORAGE property except resource_path). So identity survives, content is replaced, and the handle the
     * caller already held sees the new name. IGNORE bypasses the cache. ResourceSaver::save only touches the path
     * under FLAG_CHANGE_PATH (core/io/resource_saver.cpp:121-144), so overwriting leaves the cache alone.
     */
    fun kotlin_res_cache(dir: String, name: String, reuse: Boolean, cached: Boolean, refOk: Boolean,
        replaceId: Boolean, replaceName: Boolean, renamed: Boolean, ignore: Boolean): String {
        val path = "$dir/res.tres"
        val a = ResourceLoader.load(this, path, "", ResourceLoader.CacheMode.REUSE) ?: return "load-a-failed"
        val b = ResourceLoader.load(this, path, "", ResourceLoader.CacheMode.REUSE) ?: return "load-b-failed"
        val same = a.instanceId == b.instanceId
        val has = ResourceLoader.hasCached(path)
        val reference = ResourceLoader.getCachedRef(this, path)
        val refSame = reference != null && reference.instanceId == a.instanceId
        val held = Godot.instantiateRef("Resource", this)
        val source = held.asResource()
        source.resourceName = name
        val saved = ok(ResourceSaver.save(source, path))
        val c = ResourceLoader.load(this, path, "", ResourceLoader.CacheMode.REPLACE) ?: return "load-c-failed"
        val keptId = c.instanceId == a.instanceId
        val keptName = c.resourceName == name
        val aRenamed = a.resourceName == name
        val d = ResourceLoader.load(this, path, "", ResourceLoader.CacheMode.IGNORE) ?: return "load-d-failed"
        val bypassed = d.instanceId != a.instanceId
        d.release()
        c.release()
        reference?.release()
        held.release()
        b.release()
        a.release()
        return "reuse=" + (same == reuse) + " cached=" + (has == cached) + " ref=" + (refSame == refOk) +
            " replace_id=" + (keptId == replaceId) + " replace_name=" + (keptName == replaceName) +
            " renamed=" + (aRenamed == renamed) + " ignore=" + (bypassed == ignore) + " saved=$saved"
    }

    /**
     * The wrong type is refused and the right one accepted. Kotlin asks the engine's class test and answers null;
     * C# `Load<T>` hard-casts and throws InvalidCastException, which its driver catches. Same observable, different
     * mechanism — see the header.
     */
    fun kotlin_cast(dir: String): String {
        val path = "$dir/res.tres"
        val loaded = ResourceLoader.load(this, path) ?: return "load-failed"
        val wrong = loaded.asPackedSceneOrNull()
        val right = loaded.asResourceOrNull()
        val answer = "null=" + (wrong == null) + " right=" + (right != null)
        loaded.release()
        return answer
    }
}