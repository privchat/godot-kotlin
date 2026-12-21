#!/usr/bin/env python3
"""Exercise Kotlin completion and, optionally, the patched remote Errors tree headlessly."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from itertools import groupby
import hashlib
import json
import os
import re
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def compiler_toolchain(env):
    pin = re.search(r'kotlin\("multiplatform"\) version "([^"]+)"',
                    (ROOT / "binding/build.gradle.kts").read_text()).group(1)
    konan = Path(env.get("KONAN_DATA_DIR", Path.home() / ".konan"))
    compiler = Path(env.get("GODOT_KOTLIN_COMPLETION_KONANC",
                            konan / f"kotlin-native-prebuilt-macos-aarch64-{pin}/bin/konanc"))
    java = Path("/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home")
    tool_env = dict(env)
    if "JAVA_HOME" not in tool_env and java.is_dir():
        tool_env["JAVA_HOME"] = str(java)

    return compiler, tool_env


def attached_menu_library(scratch, env):
    compiler, compiler_env = compiler_toolchain(env)
    root = scratch / "menu-library"
    root.mkdir()
    model = root / "Menu.kt"
    contents = """package sdk.attachmentmenu

val menuTitle: String get() = "bound"
val menuCount: Int get() = 37
fun menuFormat(value: Int): String = value.toString()
"""
    model.write_text(contents)
    library = scratch / "menu.klib"
    subprocess.run([compiler, "-produce", "library", "-module-name", "editor_attachment_menu",
                    f"-Xklib-relative-path-base={root.resolve()}", model.resolve(), "-o", library],
                   check=True, env=compiler_env, timeout=30)
    pair = {"id": "menu", "klib": str(library),
            "klib_sha256": hashlib.sha256(library.read_bytes()).hexdigest()}
    manifests = []
    for variant, source in (("valid", contents), ("mismatched", contents.replace("menuTitle", "menuOther"))):
        archive_path = scratch / f"menu-{variant}-sources.zip"
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("Menu.kt", source)
        manifest = scratch / f"menu-{variant}-attachments.json"
        manifest.write_text(json.dumps({"version": 1, "libraries": [pair | {
            "sources": str(archive_path), "sources_sha256": hashlib.sha256(archive_path.read_bytes()).hexdigest(),
        }]}))
        manifests.append(manifest)
    return manifests


def attached_library(scratch, env, *, check_invalid_sources=True):
    compiler, compiler_env = compiler_toolchain(env)
    source_root = scratch / "external"
    declaration = source_root / "p5233/External.kt"
    declaration.parent.mkdir(parents=True)
    declaration.write_text("""package p5233.external

import p5233.sibling.CrossPackageTarget as ImportedConstructorInput
import p5233.shadow.ImportedInput
import p5233.shadow.DefaultShadowInput

fun String.`object`(value: Int): String = "int:" + value

// 🧪 The multiline overload follows a supplementary UTF-16 character.
fun String.
    `object`(
        value: String,
    ): String = "text:" + value

fun String.`format label`(value: Int): String = "int:" + value

// 🧪 This overload also exercises the source span after a supplementary character.
fun String.
    `format label`(
        value: String,
    ): String = "text:" + value

fun String.`café`(value: Int): String = "composed:" + value
fun String.`cafe\u0301`(value: Int): String = "decomposed:" + value

// 🧪 The decomposed-name overload has a UTF-16 source coordinate.
fun String.
    `cafe\u0301`(
        value: String,
    ): String = "text:" + value

class P5247BinaryModel {
    val p5247BinaryMember: Int get() = 7
    var p5249BinaryMember: Int = 0
    var p5256Compound: Int = 0
        set(value) { field = value }
    val p5256Accumulator = P5256Accumulator()
}

class P5256Accumulator {
    operator fun plusAssign(value: Int) { check(value >= 0) }
}

val String.`in`: Int get() = length
val String.`item count`: Int get() = length
val String.`me\u0301trica`: Int get() = length

var String.p5249BinaryExtension: Int
    get() = length
    set(value) { check(value >= 0) }

var String.p5256CompoundExtension: Int
    get() = length
    set(value) { check(value >= 1) }

class P5248ConstructorModel {
    val value: String
    constructor(value: Int) { this.value = value.toString() }
    constructor(value: String) { this.value = value }
}

class AnchorInput
class AnchorOther

class FunctionAnchor {
    constructor(callback: ((item: p5233.external.AnchorInput) -> Int)? = null) {
        check(callback?.invoke(AnchorInput()) != -1)
    }
    constructor(value: Int) { check(value >= 0) }
}

private fun <Domain, Shape> attachedDefault(): Domain? = null

class GenericDefaultAnchor {
    constructor(input: p5233.external.AnchorInput? = attachedDefault<p5233.external.AnchorInput, List<Int>>(),
                limit: Int = 1, enabled: Boolean = 2 < 3) {
        check(!enabled || input != null || limit > 0)
    }
    constructor(value: Int) { check(value >= 0) }
}

typealias ConstructorAlias = ConstructorTarget
typealias ConstructorTarget = p5233.external.AnchorInput

class AliasedTypeAnchor(val input: p5233.external.ConstructorAlias? = null)

typealias CrossFileInput = p5233.external.SiblingInput
class CrossFileAliasAnchor(val input: CrossFileInput? = null)

typealias CrossPackageInput = p5233.sibling.CrossPackageTarget
class CrossPackageAliasAnchor(val input: CrossPackageInput? = null)

class ImportedAliasAnchor(val input: ImportedConstructorInput? = null)
class QualifiedAliasAnchor(val input: p5233.sibling.CrossPackageTarget? = null)
class BareSiblingAliasAnchor(val input: BareSiblingInput? = null)
class PlainTargetAliasAnchor(val input: PlainSiblingInput? = null)
typealias ClosedListInput = List<p5233.external.SiblingAlpha?>
class ClosedListAliasAnchor(val objects: ClosedListInput = emptyList())
typealias ClosedCallbackInput = (List<PlainSiblingInput?>) -> Int
class ClosedCallbackAliasAnchor(val render: ClosedCallbackInput = { it.size })
typealias ChainedLeaf = List<p5233.external.AnchorInput>
typealias ChainedLink = ChainedLeaf
typealias ChainedRoot = ChainedLink
typealias ChainedMap = Map<String, ChainedRoot?>
typealias ChainedSelector = (ChainedRoot) -> Int
class ChainedListAnchor(val items: ChainedRoot = emptyList())
class ChainedMapAnchor(val map: ChainedMap = emptyMap())
class ChainedCallbackAnchor(val selector: ChainedSelector = { it.size })
typealias GenericItems<Item> = List<Item>
typealias GenericIndex<Key, Item> = Map<Key, GenericItems<Item?>>
typealias GenericSelector<Item> = (GenericItems<Item>) -> Int
class GenericItemsAnchor(val items: GenericItems<AnchorInput> = emptyList())
class GenericIndexAnchor(val index: GenericIndex<String, AnchorInput> = emptyMap())
class GenericSelectorAnchor(val selector: GenericSelector<AnchorInput> = { it.size })


typealias NullableOwnerInput = p5233.external.NullableSiblingInput
class NullableAliasAnchor(val input: NullableOwnerInput? = null)
class NestedTypesAliasAnchor {
    constructor(items: List<PlainSiblingInput?> = emptyList()) { require(items.size >= 0) }
    constructor(select: (List<PlainSiblingInput?>) -> Int) { require(select(emptyList()) >= 0) }
}
class ImportedTargetAliasAnchor(val input: ImportedInput? = null)
class DefaultShadowAliasAnchor(val input: DefaultShadowInput? = null)

class ReceiverAnchor(val callback: p5233.external.AnchorInput.() -> Int = { 0 })
class SuspendedAnchor(val callback: suspend (p5233.external.AnchorInput) -> Int = { 0 })
class ContextualAnchor(val callback: context(p5233.external.AnchorInput) () -> Int = { 0 })

data class P5265PrimaryData(val text: String)
open class P5265OpenPrimary public constructor(val count: Int)

annotation class P5266Tag
@P5266Tag
@kotlin.Suppress(names = ["unused", "UNUSED_PARAMETER"])
data class P5266AnnotatedData(val label: String)

@P5266Tag
@kotlin.Suppress(names = ["unused"])
data class `when`(val label: String)

fun String.p5233ReferenceFormatText(value: String): Int = length + value.length
fun String.p5233ReferenceFormatNumber(value: Int): Int = length + value
""")
    sibling = declaration.with_name("Sibling.kt")
    sibling.write_text("""package p5233.external

typealias SiblingInput = p5233.external.SiblingAlpha
typealias BareSiblingInput = p5233.external.SiblingAlpha
typealias PlainSiblingInput = SiblingAlpha
typealias NullableSiblingInput = NullableTerminalInput?
typealias NullableTerminalInput = SiblingAlpha?

class SiblingAlpha
class SiblingBravo
""")
    foreign = declaration.with_name("Foreign.kt")
    foreign.write_text("""package p5233.sibling

typealias CrossPackageTarget = p5233.sibling.CrossPackageAlpha

class CrossPackageAlpha
class CrossPackageBravo
""")
    shadow = declaration.with_name("Shadow.kt")
    shadow.write_text("""package p5233.shadow

import p5233.sibling.CrossPackageAlpha as ImportedTarget

typealias ImportedInput = ImportedTarget
typealias DefaultShadowInput = List

class List
class Miss
""")
    library = scratch / "external.klib"
    subprocess.run([compiler, "-produce", "library", "-module-name", "p5233_external",
                    f"-Xklib-relative-path-base={source_root.resolve()}",
                    declaration.resolve(), sibling.resolve(), foreign.resolve(), shadow.resolve(),
                    "-o", library],
                   check=True, env=compiler_env, timeout=30)
    sources = scratch / "external-sources.zip"
    with zipfile.ZipFile(sources, "w") as archive:
        archive.write(declaration, "attached/p5233/External.kt")
        archive.write(sibling, "attached/p5233/Sibling.kt")
        archive.write(foreign, "attached/p5233/Foreign.kt")
        archive.write(shadow, "attached/p5233/Shadow.kt")
    pair = {
        "id": "external",
        "klib": str(library),
        "klib_sha256": hashlib.sha256(library.read_bytes()).hexdigest(),
        "sources": str(sources),
        "sources_sha256": hashlib.sha256(sources.read_bytes()).hexdigest(),
        "archive_prefix": "attached",
    }
    manifest = scratch / "attachments.json"
    manifest.write_text(json.dumps({"version": 1, "libraries": [pair]}))
    if not check_invalid_sources:
        return manifest

    # Test the same executable host with a wrong binary digest, wrong archive digest,
    # and a correctly hashed but coordinate-mismatched archive.
    mismatched = scratch / "misaligned-sources.zip"
    with zipfile.ZipFile(mismatched, "w") as archive:
        archive.writestr("attached/p5233/External.kt", "\n" + declaration.read_text())
    buffer = scratch / "buffer.kt"
    content = 'import p5233.external.`object` as p5233Format\nfun inspect() = "sample".p5233Format(7)\n'
    buffer.write_text(content)
    start = content.rindex("p5233Format")
    output = scratch / "answer"
    empty_project = scratch / "empty-project"
    empty_project.mkdir()
    invalid = scratch / "invalid-attachments.json"
    for override in (
        {"klib_sha256": "0" * 64},
        {"sources_sha256": "0" * 64},
        {"sources": str(mismatched), "sources_sha256": hashlib.sha256(mismatched.read_bytes()).hexdigest()},
    ):
        invalid.write_text(json.dumps({"version": 1, "libraries": [pair | override]}))
        subprocess.run([env["GODOT_KOTLIN_COMPLETION_HOST"], buffer, output, empty_project,
                        f"--lookup={start}:{start + len('p5233Format')}", "res://scripts/debug_store.kt"],
                       check=True, env=dict(env, GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS=str(invalid)),
                       timeout=20)
        answer = output.read_text()
        if "LIB\t" in answer or ("sources" in override) != ("1 p5233Format - 0" in answer):
            raise RuntimeError("third-party source attachment accepted invalid provenance or coordinates")
    def refuse_source(filename, text, content, name, kind, additional_sources=()):
        archive_path = scratch / filename
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("attached/p5233/External.kt", text)
            for path, sibling_text in additional_sources:
                archive.writestr(path, sibling_text)
        invalid.write_text(json.dumps({"version": 1, "libraries": [pair | {
            "sources": str(archive_path), "sources_sha256": hashlib.sha256(archive_path.read_bytes()).hexdigest(),
        }]}))
        buffer.write_text(content)
        start = content.rindex(name)
        subprocess.run([env["GODOT_KOTLIN_COMPLETION_HOST"], buffer, output, empty_project,
                        f"--lookup={start}:{start + len(name)}", "res://scripts/debug_store.kt"],
                       check=True, env=dict(env, GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS=str(invalid)), timeout=20)
        answer = output.read_text()
        if "LIB\t" in answer or f"{kind} {name} - 0" not in answer:
            raise RuntimeError(f"third-party source attachment accepted invalid {filename}")

    # Retain the same UTF-16 length and line positions in each mismatched archive.
    text = declaration.read_text()
    misleading = text.replace("    `object`(", "  /*`object`(")
    misleading = misleading.replace("        value: String,", "      */value: String,")
    refuse_source("comment-only-sources.zip", misleading,
                  content.replace("p5233Format(7)", 'p5233Format("value")'), "p5233Format", 1)
    refuse_source("wrong-escaped-function.zip", text.replace("`object`(", "`objeck`("),
                  content, "p5233Format", 1)
    refuse_source("bare-function-keyword.zip", text.replace("`object`(", " object ("),
                  content, "p5233Format", 1)
    property_call = ('import p5233.external.`in` as p5247BinaryAlias\n'
                     'fun inspect(text: String?) = text?.p5247BinaryAlias\n')
    refuse_source("wrong-escaped-property.zip", text.replace("String.`in`:", "String.`is`:"),
                  property_call, "p5247BinaryAlias", 4)
    refuse_source("bare-property-keyword.zip", text.replace("String.`in`:", "String. in :"),
                  property_call, "p5247BinaryAlias", 4)
    spaced_function_call = content.replace("`object` as", "`format label` as")
    refuse_source("wrong-spaced-function.zip", text.replace("`format label`(", "`format table`("),
                  spaced_function_call, "p5233Format", 1)
    spaced_property_call = property_call.replace("`in` as", "`item count` as")
    refuse_source("wrong-spaced-property.zip", text.replace("String.`item count`:", "String.`item mount`:"),
                  spaced_property_call, "p5247BinaryAlias", 4)
    accented_function_call = content.replace("`object` as", "`cafe\u0301` as")
    refuse_source("normalized-function-name.zip", text.replace("`cafe\u0301`(", "`café` ("),
                  accented_function_call, "p5233Format", 1)
    accented_property_call = property_call.replace("`in` as", "`me\u0301trica` as")
    refuse_source("normalized-property-name.zip", text.replace("String.`me\u0301trica`:", "String.`métrica` :"),
                  accented_property_call, "p5247BinaryAlias", 4)
    wrong_function_reference = text.replace("`object`(\n        value: String,",
                                            "`object`(\n        value: Double,")
    assert len(wrong_function_reference) == len(text) and wrong_function_reference != text
    refuse_source("wrong-function-reference-parameter.zip", wrong_function_reference,
                  "import p5233.external.`object` as SourceFunction\n"
                  "val inspect: (String, String) -> String = String::SourceFunction\n",
                  "SourceFunction", 1)
    refuse_source("wrong-property-reference-name.zip",
                  text.replace("String.p5249BinaryExtension:", "String.x5249BinaryExtension:"),
                  "import p5233.external.p5249BinaryExtension as SourceProperty\n"
                  "val inspect = String::SourceProperty\n", "SourceProperty", 4)
    name = "P5248ConstructorModel"
    refuse_source("wrong-constructor-owner.zip", text.replace(f"class {name}", "class X5248ConstructorModel"),
                  f"import p5233.external.{name}\nfun inspect() = {name}(7)\n", name, 1)
    wrong_reference = text.replace("constructor(value: String) { this.value = value }",
                                   "constructor(value: Double) { this.value = value }")
    assert len(wrong_reference) == len(text) and wrong_reference != text
    refuse_source("wrong-constructor-reference-parameter.zip", wrong_reference,
                  "import p5233.external.P5248ConstructorModel as SourceConstructor\n"
                  "val inspect: (String) -> Any = ::SourceConstructor\n",
                  "SourceConstructor", 1)
    name = "FunctionAnchor"
    function_call = (
        "import p5233.external.FunctionAnchor\n"
        "import p5233.external.AnchorInput\n"
        "fun inspect() = FunctionAnchor({ _: AnchorInput -> 1 })\n"
    )
    wrong_type = text.replace("item: p5233.external.AnchorInput", "item: p5233.external.AnchorOther")
    refuse_source("wrong-grouped-function-constructor.zip", wrong_type, function_call, name, 1)
    name = "GenericDefaultAnchor"
    default_call = f"import p5233.external.{name}\nfun inspect() = {name}()\n"
    wrong_type = text.replace("input: p5233.external.AnchorInput?", "input: p5233.external.AnchorOther?")
    refuse_source("wrong-constructor-type-before-generic-default.zip", wrong_type, default_call, name, 1)
    alias_declaration = "typealias ConstructorTarget = p5233.external.AnchorInput"
    changed_alias = "typealias ConstructorTarget = p5233.external.AnchorOther"
    assert len(alias_declaration) == len(changed_alias) and text.count(alias_declaration) == 1
    refuse_source("wrong-constructor-typealias.zip", text.replace(alias_declaration, changed_alias),
                  "import p5233.external.AliasedTypeAnchor\nfun inspect() = AliasedTypeAnchor()\n",
                  "AliasedTypeAnchor", 1)
    sibling_text = sibling.read_text()
    wrong_sibling = sibling_text.replace("= p5233.external.SiblingAlpha", "= p5233.external.SiblingBravo")
    assert len(wrong_sibling) == len(sibling_text) and wrong_sibling != sibling_text
    refuse_source("wrong-cross-file-constructor-typealias.zip", text,
                  "import p5233.external.CrossFileAliasAnchor\nfun inspect() = CrossFileAliasAnchor()\n",
                  "CrossFileAliasAnchor", 1, [("attached/p5233/Sibling.kt", wrong_sibling)])
    foreign_text = foreign.read_text()
    wrong_foreign = foreign_text.replace("= p5233.sibling.CrossPackageAlpha", "= p5233.sibling.CrossPackageBravo")
    assert len(wrong_foreign) == len(foreign_text) and wrong_foreign != foreign_text
    refuse_source("wrong-cross-package-constructor-typealias.zip", text,
                  "import p5233.external.CrossPackageAliasAnchor\nfun inspect() = CrossPackageAliasAnchor()\n",
                  "CrossPackageAliasAnchor", 1, [("attached/p5233/Foreign.kt", wrong_foreign)])
    for name in ("ImportedAliasAnchor", "QualifiedAliasAnchor"):
        refuse_source(f"wrong-constructor-{name}.zip", text,
                      f"import p5233.external.{name}\nfun inspect() = {name}()\n",
                      name, 1, [("attached/p5233/Foreign.kt", wrong_foreign)])
    for name, shape in (
        ("ReceiverAnchor", "p5233.external.AnchorInput.()"),
        ("SuspendedAnchor", "suspend (p5233.external.AnchorInput)"),
        ("ContextualAnchor", "context(p5233.external.AnchorInput) ()"),
    ):
        plain = "(p5233.external.AnchorInput)".ljust(len(shape))
        original = f"class {name}(val callback: {shape} -> Int"
        stale = f"class {name}(val callback: {plain} -> Int"
        assert len(original) == len(stale) and text.count(original) == 1
        refuse_source(f"wrong-constructor-function-shape-{name}.zip", text.replace(original, stale),
                      f"import p5233.external.{name}\nfun inspect() = {name}()\n", name, 1)
    name = "P5265PrimaryData"
    refuse_source("wrong-modified-constructor-owner.zip", text.replace(f"data class {name}", "data class X5265PrimaryData"),
                  f"import p5233.external.{name}\nfun inspect() = {name}(\"value\")\n", name, 1)
    name = "P5266AnnotatedData"
    malformed = text.replace('names = ["unused", "UNUSED_PARAMETER"]', 'names = ("unused", "UNUSED_PARAMETER")')
    refuse_source("malformed-constructor-annotation.zip", malformed,
                  f"import p5233.external.{name}\nfun inspect() = {name}(\"value\")\n", name, 1)
    escaped_call = 'import p5233.external.`when` as AnnotatedAlias\nfun inspect() = AnnotatedAlias("value")\n'
    refuse_source("wrong-escaped-constructor-owner.zip", text.replace("class `when`", "class `whom`"),
                  escaped_call, "AnnotatedAlias", 1)
    name = "p5249BinaryMember"
    refuse_source("wrong-property-mutability.zip", text.replace(f"var {name}", f"val {name}"),
                  "import p5233.external.P5247BinaryModel\n"
                  f"fun inspect(model: P5247BinaryModel) {{ model.{name} = 7 }}\n", name, 4)
    name = "p5256Compound"
    refuse_source("wrong-compound-setter.zip", text.replace("set(value) { field = value }", "get(value) { field = value }"),
                  "import p5233.external.P5247BinaryModel\n"
                  f"fun inspect(model: P5247BinaryModel) {{ model.{name} += 7 }}\n", name, 4)
    refuse_source("wrong-direct-setter.zip", text.replace("set(value) { field = value }", "get(value) { field = value }"),
                  "import p5233.external.P5247BinaryModel\n"
                  f"fun inspect(model: P5247BinaryModel) {{ model.{name} = 7 }}\n", name, 4)
    name = "p5256CompoundExtension"
    commented = text.replace("    set(value) { check(value >= 1) }", "  /*set(value) { check(value >= 1)*/")
    refuse_source("commented-setter.zip", commented,
                  f"import p5233.external.{name}\nfun inspect(text: String) {{ text.{name} = 7 }}\n", name, 4)
    print("KOTLIN_COMPILER_ATTACHMENT_REFUSALS binary_digest=true source_digest=true coordinates=true comment_only=true "
          "constructor_owner=true property_mutability=true compound_setter=true direct_setter=true modified_constructor_owner=true "
          "annotated_constructor_owner=true escaped_constructor_owner=true commented_setter=true "
          "escaped_function_name=true escaped_property_name=true bare_keywords=true "
          "spaced_function_name=true spaced_property_name=true unicode_spelling=true "
          "function_reference_parameter=true property_reference_name=true")
    return manifest


def wrong_bare_sibling_alias_attachment(scratch, manifest):
    pair = json.loads(manifest.read_text())["libraries"][0]
    archive = scratch / "wrong-bare-sibling-alias-sources.zip"
    with zipfile.ZipFile(pair["sources"]) as correct, zipfile.ZipFile(archive, "w") as wrong:
        for member in correct.infolist():
            content = correct.read(member)
            replacements = {
                "attached/p5233/External.kt": (
                    (b"typealias ClosedListInput = List<p5233.external.SiblingAlpha?>",
                     b"typealias ClosedListInput = List<p5233.external.SiblingBravo?>"),
                    (b"typealias ChainedLeaf = List<p5233.external.AnchorInput>",
                     b"typealias ChainedLeaf = List<p5233.external.AnchorOther>"),
                    (b"typealias GenericItems<Item> = List<Item>",
                     b"typealias GenericItems<Item> = Set <Item>"),
                ),
                "attached/p5233/Sibling.kt": (
                    (b"typealias BareSiblingInput = p5233.external.SiblingAlpha",
                     b"typealias BareSiblingInput = p5233.external.SiblingBravo"),
                    (b"typealias PlainSiblingInput = SiblingAlpha", b"typealias PlainSiblingInput = SiblingBravo"),
                    (b"typealias NullableTerminalInput = SiblingAlpha?", b"typealias NullableTerminalInput = SiblingBravo?"),
                ),
                "attached/p5233/Shadow.kt": (
                    (b"import p5233.sibling.CrossPackageAlpha as ImportedTarget",
                     b"import p5233.sibling.CrossPackageBravo as ImportedTarget"),
                    (b"typealias DefaultShadowInput = List", b"typealias DefaultShadowInput = Miss"),
                ),
            }
            for original, replaced in replacements.get(member.filename, ()):
                assert len(original) == len(replaced) and content.count(original) == 1
                content = content.replace(original, replaced)
            wrong.writestr(member.filename, content)
    result = scratch / "wrong-bare-sibling-alias.json"
    result.write_text(json.dumps({"version": 1, "libraries": [pair | {
        "sources": str(archive), "sources_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
    }]}))
    return result


def unproven_alias_attachments(scratch, manifest):
    pair = json.loads(manifest.read_text())["libraries"][0]
    cases = {
        "file-budget": {f"Filler{index}.kt": f"package filler\nclass Filler{index}\n"
                        for index in range(65)},
        "byte-budget": {"Filler.kt": "package filler\n// " + "x" * (512 * 1024) + "\n"},
        "ambiguous-terminal": {"Duplicate.kt": "package p5233.sibling\nclass CrossPackageAlpha\n"},
    }
    for case, extras in cases.items():
        archive = scratch / f"unproven-alias-{case}.zip"
        with zipfile.ZipFile(pair["sources"]) as original, zipfile.ZipFile(archive, "w") as changed:
            for member in original.infolist():
                changed.writestr(member.filename, original.read(member))
            for name, source in extras.items():
                changed.writestr("attached/additional/" + name, source)
        result = scratch / f"unproven-alias-{case}.json"
        result.write_text(json.dumps({"version": 1, "libraries": [pair | {
            "sources": str(archive), "sources_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        }]}))
        yield case, result


def gradle_dependencies(scratch, project, env):
    compiler, tool_env = compiler_toolchain(env)
    repository = scratch / "maven"
    source_root = scratch / "gradle-producer" / "p5234" / "fixture"
    source_root.mkdir(parents=True)
    group, version = "p5234.fixture", "1.0"
    native_attributes = {
        "org.jetbrains.kotlin.platform.type": "native",
        "org.jetbrains.kotlin.native.target": "macos_arm64",
    }
    libraries = {}
    for module, body, dependency in (
        ("detail", 'fun detail(value: Int): String = value.toString()\n', None),
        ("format", 'fun String.p5234Format(value: Int): String = this + detail(value)\n', "detail"),
    ):
        folder = repository / "p5234/fixture" / module / version
        folder.mkdir(parents=True)
        declaration = source_root / (module.capitalize() + ".kt")
        declaration.write_text("package p5234.fixture\n\n" + body)
        binary = folder / f"{module}-{version}.klib"
        dependencies = ["-library", libraries[dependency]] if dependency else []
        subprocess.run([compiler, "-produce", "library", "-module-name", f"p5234_{module}",
                        *dependencies, declaration.resolve(), "-o", binary], check=True, env=tool_env, timeout=30)
        libraries[module] = binary
        archive = folder / f"{module}-{version}-sources.jar"
        with zipfile.ZipFile(archive, "w") as sources:
            sources.write(declaration, f"macosArm64Main/p5234/fixture/{declaration.name}")
        binary_variant = {
            "name": "macosArm64ApiElements-published",
            "attributes": native_attributes | {"org.gradle.category": "library", "org.gradle.usage": "kotlin-api"},
            "files": [{"name": binary.name, "url": binary.name}],
        }
        if dependency:
            binary_variant["dependencies"] = [{"group": group, "module": dependency, "version": {"requires": version}}]
        source_variant = {
            "name": "macosArm64SourcesElements-published",
            "attributes": native_attributes | {"org.gradle.category": "documentation", "org.gradle.docstype": "sources"},
            "files": [{"name": archive.name, "url": archive.name}],
        }
        metadata = {"formatVersion": "1.1", "component": {"group": group, "module": module, "version": version},
                    "variants": [binary_variant, source_variant]}
        (folder / f"{module}-{version}.module").write_text(json.dumps(metadata))
        (folder / f"{module}-{version}.pom").write_text(
            f"<project><!-- do_not_remove: published-with-gradle-metadata -->"
            f"<modelVersion>4.0.0</modelVersion><groupId>{group}</groupId>"
            f"<artifactId>{module}</artifactId><version>{version}</version></project>")

    model = scratch / "editor-build"
    tools = model / "compiler-tools"
    tools.mkdir(parents=True)
    build = Path(env.get("GODOT_KOTLIN_COMPLETION_BUILD_DIR", ROOT / "binding/build")).resolve()
    (model / "classes").symlink_to(build / "classes")
    (tools / "godot-editor-completion.jar").symlink_to(build / "compiler-tools/godot-editor-completion.jar")
    workspace_module = scratch / "workspace-library"
    workspace_source = workspace_module / "src/macosArm64Main/kotlin/p5234/fixture"
    workspace_source.mkdir(parents=True)
    (workspace_module / "build.gradle.kts").write_text(
        'plugins { kotlin("multiplatform") }\nkotlin { macosArm64() }\n')
    (workspace_source / "Workspace.kt").write_text(
        "package p5234.fixture\n\nfun workspaceVisible(value: Int): Int = value + 1\n"
        "internal fun workspaceHidden(value: Int): Int = value + 2\n")
    init = scratch / "local-dependencies.gradle"
    init.write_text("""
settingsEvaluated { settings ->
    settings.include(":workspaceProbe")
    settings.project(":workspaceProbe").projectDir = new File(System.getenv("GODOT_KOTLIN_GRADLE_PROBE_MODULE"))
    settings.dependencyResolutionManagement.repositories.maven {
        url = uri(System.getenv("GODOT_KOTLIN_GRADLE_PROBE_REPO"))
        content { includeGroup("p5234.fixture") }
    }
}
gradle.projectsEvaluated {
    def sourceSets = rootProject.extensions.getByName("kotlin").sourceSets
    def sourceSet = sourceSets.getByName("macosArm64Main")
    sourceSet.dependencies {
        implementation("p5234.fixture:format:1.0")
        implementation(rootProject.project(":workspaceProbe"))
    }
    sourceSets.getByName("macosArm64Test").kotlin.srcDir(System.getenv("GODOT_KOTLIN_GRADLE_PROBE_TEST"))
    sourceSet.kotlin.srcDir(System.getenv("GODOT_KOTLIN_GRADLE_PROBE_LOCAL"))
    sourceSet.kotlin.srcDir(System.getenv("GODOT_KOTLIN_GRADLE_PROBE_EXTERNAL"))
    sourceSet.kotlin.srcDir(System.getenv("GODOT_KOTLIN_GRADLE_PROBE_REFUSED"))
    sourceSet.kotlin.srcDir(System.getenv("GODOT_KOTLIN_GRADLE_PROBE_ALIAS"))
}
""")
    local = project / "gradle-custom/native-kotlin"
    external = scratch / "outside-sources/trusted-workspace/sibling-kotlin"
    refused = scratch / "outside-sources/unauthorized"
    alias = external.parent / "alias-kotlin"
    test = project / "gradle-custom/test-kotlin"
    command = [ROOT / "binding/gradlew", "-p", ROOT / "binding", "--offline", "--console=plain",
               "--max-workers=2", "-I", init, f"-Pgodot.project={project}", f"-Pgodot.buildDir={model}"]
    fixture_env = dict(tool_env, GODOT_KOTLIN_GRADLE_PROBE_REPO=str(repository),
                       GODOT_KOTLIN_GRADLE_PROBE_LOCAL=str(local),
                       GODOT_KOTLIN_GRADLE_PROBE_EXTERNAL=str(external),
                       GODOT_KOTLIN_GRADLE_PROBE_REFUSED=str(refused),
                       GODOT_KOTLIN_GRADLE_PROBE_ALIAS=str(alias),
                       GODOT_KOTLIN_GRADLE_PROBE_MODULE=str(workspace_module),
                       GODOT_KOTLIN_GRADLE_PROBE_TEST=str(test))
    result = subprocess.run([*command, "writeEditorCompletionDependencyAttachments", "writeEditorCompletionSourceRoots"],
                            capture_output=True, text=True, timeout=90, env=fixture_env)
    log = ROOT / "logs/development/kcompilercompletion-gradle.log"
    log.write_text(result.stdout + result.stderr + f"\n[exit {result.returncode}]\n")
    manifest = tools / "gradle-dependencies/attachments.json"
    if result.returncode or "KOTLIN_GRADLE_DEPENDENCIES binaries=3 sources=3" not in result.stdout:
        raise RuntimeError(f"offline Gradle dependency discovery failed; see {log}")
    attachment_model = json.loads(manifest.read_text())
    entries = attachment_model["libraries"]
    if {entry["component"] for entry in entries} != {f"{group}:detail:{version}", f"{group}:format:{version}", "project ':workspaceProbe'"}:
        raise RuntimeError("offline Gradle omitted a transitive dependency or changed the selected components")
    roots_file = project / ".godot/kotlin-source-roots.txt"
    main_roots = roots_file.read_bytes()
    roots = main_roots.decode().splitlines()
    if (roots[1:2] != ["COMPILATION\tmain"] or attachment_model.get("compilation") != "main"
            or attachment_model.get("roots_sha256") != hashlib.sha256(main_roots).hexdigest()):
        raise RuntimeError(f"Gradle main roots and dependency attachments do not describe the same compilation; see {log}")
    expected = {local.relative_to(project).as_posix(), str(external.resolve()),
                str(refused.resolve()), str(alias.resolve())}
    if not expected.issubset(roots[1:]) or roots[0] != "godot-kotlin-source-roots-v1":
        raise RuntimeError(f"Gradle did not publish the configured macOS local and external source sets; see {log}")
    selection = subprocess.run([*command, "-Pgodot.editorCompilation=test", "writeEditorCompletionSourceRoots"],
                               capture_output=True, text=True, timeout=60, env=fixture_env)
    with log.open("a") as output:
        output.write(selection.stdout + selection.stderr + f"\n[test compilation exit {selection.returncode}]\n")
    test_root = test.relative_to(project).as_posix()
    test_roots = roots_file.read_text().splitlines()
    if (selection.returncode or test_root in roots or test_roots[1:2] != ["COMPILATION\ttest"]
            or not (expected | {test_root}).issubset(test_roots)):
        raise RuntimeError(f"Gradle did not publish the selected test and associated main roots; see {log}")
    roots_file.write_bytes(main_roots)
    print("KOTLIN_GRADLE_DEPENDENCIES offline=true direct=true transitive=true project=true sources=3")
    print("KOTLIN_GRADLE_COMPILATION main=true test=true associated_main=true")
    print("KOTLIN_GRADLE_SOURCE_ROOTS local=true external=true authorization_required=true")
    return model


def prepare_mirror_depth_fixture(project):
    # Hidden until the dedicated probe so this workload does not inflate earlier requests.
    mirrors = project / ".p5268-index-mirrors"
    mirrors.mkdir()
    integer_factory = (
        "package p5268.layer\nfun makeP5268Receiver(value: Int) = P5268Ignored(value)\n"
        "class P5268Ignored(val value: Int) { fun p5268PickWrong() = value }\n"
    )
    for index in range(800):
        (mirrors / f"Mirror{index:03}.kt").write_text(integer_factory)
    (mirrors / "ZZFactory.kt").write_text(
        "package p5268.layer\nfun makeP5268Receiver(value: String) =\n"
        "    p5268.target.\n        buildP5268Receiver(value)\n")
    (mirrors / "Target.kt").write_text(
        "package p5268.target\nfun buildP5268Receiver(value: String) = P5268Receiver(value)\n"
        "class P5268Receiver(value: String) : p5268.depth.level00.Layer00(value)\n")
    for index in range(89):
        (mirrors / f"Depth{index:02}.kt").write_text(
            f"package p5268.depth.level{index:02}\n"
            f"open class Layer{index:02}(value: String) : p5268.depth.level{index + 1:02}.Layer{index + 1:02}(value)\n")
    (mirrors / "Depth89.kt").write_text(
        "package p5268.depth.level89\n"
        "open class Layer89(private val value: String) { fun p5268PickExact() = value }\n")
    # Distinct packages exceed the small-project fallback even in the isolated fixture.
    for index in range(192):
        (mirrors / f"Noise{index:03}.kt").write_text(
            f"package p5268.unrelated.noise{index:03}\nfun noise{index:03}() = {index}\n")


ANALYSIS_PROBES = {
    "kanalysistypedaliasreference": ("KOTLIN_ANALYSIS_TYPED_ALIAS_REFERENCE_RESULT failures=0",
        "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisgroupedboundreceivers": ("KOTLIN_ANALYSIS_GROUPED_BOUND_RECEIVERS_RESULT failures=0",
        "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisboundextensionreceivers": ("KOTLIN_ANALYSIS_BOUND_EXTENSION_RECEIVERS_RESULT failures=0",
        "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisreceiverfunctionreference": ("KOTLIN_ANALYSIS_RECEIVER_FUNCTION_REFERENCE_RESULT failures=0",
        "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisrangereference": ("KOTLIN_ANALYSIS_RANGE_REFERENCE_RESULT failures=0",
        "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysiscompoundassignreference": ("KOTLIN_ANALYSIS_COMPOUND_ASSIGN_REFERENCE_RESULT failures=0",
        "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysiscomparisonreference": ("KOTLIN_ANALYSIS_COMPARISON_REFERENCE_RESULT failures=0",
        "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysiscontainsreference": ("KOTLIN_ANALYSIS_CONTAINS_REFERENCE_RESULT failures=0",
        "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisdelegatedconstructorreference": ("KOTLIN_ANALYSIS_DELEGATED_CONSTRUCTOR_REFERENCE_RESULT failures=0",
        "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisindexedsetreference": ("KOTLIN_ANALYSIS_INDEXED_SET_REFERENCE_RESULT failures=0",
        "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisinvokelambdareference": ("KOTLIN_ANALYSIS_INVOKE_LAMBDA_REFERENCE_RESULT failures=0",
        "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisexplicitinvokereference": ("KOTLIN_ANALYSIS_EXPLICIT_INVOKE_REFERENCE_RESULT failures=0",
                                            "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisinvokedreference": ("KOTLIN_ANALYSIS_INVOKED_REFERENCE_RESULT failures=0",
                                   "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisoperatorreference": ("KOTLIN_ANALYSIS_OPERATOR_REFERENCE_RESULT failures=0",
                                    "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysiscompoundindexreference": ("KOTLIN_ANALYSIS_COMPOUND_INDEX_REFERENCE_RESULT failures=0",
                                         "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisindexreference": ("KOTLIN_ANALYSIS_INDEX_REFERENCE_RESULT failures=0",
                                 "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisinfixreference": ("KOTLIN_ANALYSIS_INFIX_REFERENCE_RESULT failures=0",
                                "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysiswrappeddelegatereference": ("KOTLIN_ANALYSIS_WRAPPED_DELEGATE_REFERENCE_RESULT failures=0",
                                            "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisgetterreference": ("KOTLIN_ANALYSIS_GETTER_REFERENCE_RESULT failures=0",
                                 "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysislazyreference": ("KOTLIN_ANALYSIS_LAZY_REFERENCE_RESULT failures=0",
                               "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisdefaultreference": ("KOTLIN_ANALYSIS_DEFAULT_REFERENCE_RESULT failures=0",
                                  "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysiselvisreference": ("KOTLIN_ANALYSIS_ELVIS_REFERENCE_RESULT failures=0",
                                "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysistrailingreference": ("KOTLIN_ANALYSIS_TRAILING_REFERENCE_RESULT failures=0",
                                   "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisreturnreference": ("KOTLIN_ANALYSIS_RETURN_REFERENCE_RESULT failures=0",
                                 "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysislambdareference": ("KOTLIN_ANALYSIS_LAMBDA_REFERENCE_RESULT failures=0",
                                 "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisblockreference": ("KOTLIN_ANALYSIS_BLOCK_REFERENCE_RESULT failures=0",
                                "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisbranchreference": ("KOTLIN_ANALYSIS_BRANCH_REFERENCE_RESULT failures=0",
                                 "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisassignmentreference": ("KOTLIN_ANALYSIS_ASSIGNMENT_REFERENCE_RESULT failures=0",
                                     "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisinheritedreference": ("KOTLIN_ANALYSIS_INHERITED_REFERENCE_RESULT failures=0",
                                    "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisgenericreference": ("KOTLIN_ANALYSIS_GENERIC_REFERENCE_RESULT failures=0",
                                  "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysissuspendreference": ("KOTLIN_ANALYSIS_SUSPEND_REFERENCE_RESULT failures=0",
                                  "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysissuspendlookup": ("KOTLIN_ANALYSIS_SUSPEND_LOOKUP_RESULT failures=0",
                                 "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisdatacopycallee": ("KOTLIN_ANALYSIS_DATA_COPY_CALLEE_RESULT failures=0",
                                    "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisdatacopyargument": ("KOTLIN_ANALYSIS_DATA_COPY_ARGUMENT_RESULT failures=0",
                                   "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisinnerconstructor": ("KOTLIN_ANALYSIS_INNER_CONSTRUCTOR_RESULT failures=0",
                                    "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisboundreceiverlookup": ("KOTLIN_ANALYSIS_BOUND_RECEIVER_RESULT failures=0",
                                       "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisobjectextlookup": ("KOTLIN_ANALYSIS_OBJECT_EXTENSION_RESULT failures=0",
                                  "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysiscallbackargument": ("KOTLIN_ANALYSIS_CALLBACK_ARGUMENT_RESULT failures=0",
                                  "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisqualifiedargument": ("KOTLIN_ANALYSIS_QUALIFIED_ARGUMENT_RESULT failures=0",
                                   "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysismemberinvoke": ("KOTLIN_ANALYSIS_MEMBER_INVOKE_RESULT failures=0",
                              "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisfunctionvaluelookup": ("KOTLIN_FUNCTION_VALUE_LOOKUP_RESULT failures=0",
                                     "KOTLIN_ANALYSIS_CODEEDIT selected"),
    "kanalysisnamedargumentlookup": ("KOTLIN_PARAMETER_LOOKUP_RESULT failures=0",
                                     "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysislookup": ("KOTLIN_ANALYSIS_CODEEDIT_ARGUMENTS defaults=true nullable=true spread=true",
                        "KOTLIN_ANALYSIS_CODEEDIT selected"),
    "kanalysismanylookup": ("KOTLIN_ANALYSIS_MANY_LOOKUP positional_overlay=true reordered_indexed=true",
                            "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysisnullablelookup": ("KOTLIN_ANALYSIS_NULLABLE_LOOKUP literal_overlay=true reordered_indexed=true",
                                "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysisvarargarraylookup": ("KOTLIN_ANALYSIS_VARARG_ARRAY_LOOKUP spread_overlay=true named_tail_indexed=true",
                                   "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysisvarargstringarraylookup": ("empty_direct_spread=true empty_generic_named=true invalid_arguments_refused=true",
                                         "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysisqualifiedmemberref": ("KOTLIN_ANALYSIS_QUALIFIED_MEMBER_REF_RESULT failures=0",
                                    "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisboundmemberref": ("KOTLIN_ANALYSIS_BOUND_MEMBER_REF_RESULT failures=0",
                                "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisunboundmemberref": ("KOTLIN_ANALYSIS_UNBOUND_MEMBER_REF_RESULT failures=0",
                                  "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysislexicalmember": ("KOTLIN_ANALYSIS_LEXICAL_MEMBER_RESULT failures=0",
                              "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisimplicitextensionproperty": ("KOTLIN_ANALYSIS_IMPLICIT_EXTENSION_PROPERTY_RESULT failures=0",
                                            "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysisimplicitextension": ("KOTLIN_ANALYSIS_IMPLICIT_EXTENSION_RESULT failures=0",
                                    "KOTLIN_ANALYSIS_CODEEDIT selected overlay"),
    "kanalysissamebuffercall": ("KOTLIN_ANALYSIS_SAME_BUFFER_CALL_RESULT failures=0",
                                "KOTLIN_ANALYSIS_CODEEDIT selected"),
    "kanalysissmartcastargument": ("KOTLIN_ANALYSIS_SMART_CAST_ARGUMENT_RESULT failures=0",
                                   "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysiscallreceiver": ("KOTLIN_ANALYSIS_CALL_RECEIVER_RESULT failures=0",
                              "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysisbranchargument": ("KOTLIN_ANALYSIS_BRANCH_ARGUMENT_RESULT failures=0",
                                "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysiselvisargument": ("KOTLIN_ANALYSIS_ELVIS_ARGUMENT_RESULT failures=0",
                               "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysisexplicitreadargument": ("KOTLIN_ANALYSIS_EXPLICIT_READ_ARGUMENT_RESULT failures=0",
                                      "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysisstringtemplateargument": ("KOTLIN_ANALYSIS_STRING_TEMPLATE_ARGUMENT_RESULT failures=0",
                                        "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysisindexargument": ("KOTLIN_ANALYSIS_INDEX_ARGUMENT_RESULT failures=0",
                               "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysislocalreadargument": ("KOTLIN_ANALYSIS_LOCAL_READ_ARGUMENT_RESULT failures=0",
                                  "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysisreadargument": ("KOTLIN_ANALYSIS_READ_ARGUMENT_RESULT failures=0",
                              "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysissafeargument": ("KOTLIN_ANALYSIS_SAFE_ARGUMENT_RESULT failures=0",
                               "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysisconditionalcall": ("KOTLIN_ANALYSIS_CONDITIONAL_CALL_RESULT failures=0",
                                 "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysismemberlookup": ("KOTLIN_ANALYSIS_MEMBER_LOOKUP_RESULT failures=0",
                             "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysisconstructorlookup": ("KOTLIN_ANALYSIS_CONSTRUCTOR_LOOKUP_RESULT failures=0",
                                  "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysisextensionlookup": ("KOTLIN_ANALYSIS_EXTENSION_LOOKUP_RESULT failures=0",
                                "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysiscontextlookup": ("KOTLIN_ANALYSIS_CONTEXT_LOOKUP_RESULT failures=0",
                              "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysiscontextcall": ("KOTLIN_ANALYSIS_CONTEXT_CALL_RESULT failures=0",
                            "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysisexplicittypelookup": ("KOTLIN_ANALYSIS_EXPLICIT_TYPE_LOOKUP_RESULT failures=0",
                                    "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysisextensionreference": ("KOTLIN_ANALYSIS_EXTENSION_REFERENCE_RESULT failures=0",
                                    "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysiscallablereference": ("KOTLIN_ANALYSIS_CALLABLE_REFERENCE_RESULT failures=0",
                                  "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
    "kanalysisextensionpropertylookup": ("KOTLIN_ANALYSIS_EXTENSION_PROPERTY_LOOKUP_RESULT failures=0",
                                        "KOTLIN_ANALYSIS_CODEEDIT selected indexed"),
}


def prepare_analysis_project(project):
    """Keep the complete sidecar project small enough for the Analysis API path."""
    source = ROOT / "test-project"
    (project / "addons").mkdir(parents=True)
    for addon in ("godot-kotlin", "kotlin-editor-probe"):
        subprocess.run(["cp", "-cR", source / "addons" / addon, project / "addons" / addon], check=True)
    (project / "scripts").mkdir()
    for name in ("debug_store.kt", "chain_middle.kt"):
        shutil.copy2(source / "scripts" / name, project / "scripts" / name)
    (project / ".godot").mkdir()
    shutil.copy2(source / ".godot/extension_list.cfg", project / ".godot/extension_list.cfg")
    (project / "project.godot").write_text(
        'config_version=5\n[editor_plugins]\nenabled=PackedStringArray("res://addons/kotlin-editor-probe/plugin.cfg")\n'
    )


def prepare_bare_expression_imports(project):
    (project / "scripts/BareImportedValues.kt").write_text("""package sdk.editor.values

val importedChoice: String = "yes"
val wrongValue: Int = 4
enum class ImportedStatus { READY }
""")


def held_navigation_host(directory, host):
    directory.mkdir()
    wrapper = directory / "held-host"
    wrapper.write_text(
        "#!/usr/bin/env python3\n"
        "import os, pathlib, sys, time\n"
        f"host = {str(host)!r}\n"
        "state = pathlib.Path(os.environ['GODOT_KOTLIN_NAVIGATION_PRIORITY_STATE'])\n"
        "args = sys.argv[1:]\n"
        "source = pathlib.Path(args[0])\n"
        "prefix = os.environ.get('GODOT_KOTLIN_COMPLETION_HOLD_PREFIX', 'priorityPending')\n"
        "hold = '--prefix=' + prefix in args\n"
        "if not hold and any(arg.startswith('--lookup=') for arg in args) and source.is_file():\n"
        "    hold = 'priority-hold-hover' in source.read_text()\n"
        "if not hold:\n"
        "    os.execv(host, [host, *args])\n"
        "state.write_text('running')\n"
        "deadline = time.monotonic() + 17\n"
        "while source.is_file() and time.monotonic() < deadline:\n"
        "    time.sleep(0.02)\n"
        "state.write_text('expired' if source.is_file() else 'cancelled')\n",
        encoding="utf-8",
    )
    wrapper.chmod(0o755)
    return wrapper


def prepare_indexed_completion_scope(project):
    prepare_bare_expression_imports(project)
    (project / "scripts/BareSecondChoice.kt").write_text("""package sdk.editor.values
val secondChoice: Int = 5
""")


def engine_probe_timeout(mode):
    """Wall-clock limit for one headless Godot probe session."""
    timeout = 120
    if mode == "kanalysisnamedargumentlookup":
        timeout = 90
    elif mode in ("kbudgetcallarguments", "kfunctionvaluelookup", "kanalysisfunctionvaluelookup",
                  "kcalllambdacompletion"):
        timeout = 150
    elif mode in ("kemptydotcompletion", "kbudgetemptydotcompletion"):
        timeout = 180
    elif mode in ("kbudgetauthoredcallbackcompletion", "kbudgetauthoredcallbacknavigation",
                   "kbudgetnamedlocalscope", "kbudgetinferredcallbacknavigation",
                   "kbudgetcallbackbodycompletion"):
        timeout = 300
    elif mode == "kcompilercompletion":
        timeout = 1320
    elif mode in ANALYSIS_PROBES:
        timeout = 1080
    elif mode in ("kbudgetpsigenericowners", "kbudgetpsidelegates", "kbudgetpsiinterfacedelegation", "kbudgetpsiinferreddelegates", "kbudgetpsisourcewrites", "kbudgetpsireceiverchains", "kbudgetpsireceivercompletion"):
        timeout = 380
    elif mode in ("kbudgetpsiexplicittypes", "kbudgetpsitemplatelookup", "kbudgetpsicatchscope", "kbudgetpsifunctionscope", "kbudgetpsiordinaryscope", "kbudgetpsiarithmetic", "kbudgetpsielvisexit", "kbudgetpsielvisreceiver", "kbudgetpsiconditionalreceiver", "kbudgetpsitryreceiver", "kbudgetpsiinferredtry", "kbudgetpsiinferredtrysmall", "kbudgetpsimembership", "kbudgetpsicomparison", "kbudgetpsidirectcallback", "kbudgetpsidelegatemenu", "kbudgetoverlayisolation", "kbudgetpsicallbackresult", "kbudgetpsiboundresult", "kbudgetpsinotnull", "kbudgetpsicasts", "kbudgetpsiindexedread", "kbudgetpsiindexedupdate", "kbudgetpsibranchlocal", "kbudgetpsiquallocal", "kbudgetpsiinferredlocals", "kbudgetpsidestructuredscope", "kbudgetpsibranchscope", "kbudgetpsiwhenscope", "kbudgetpsiloopscope", "kbudgetpsigenericscope", "kbudgetpsifunctiontypes", "kbudgetpsieffects", "kbudgetpsicontexttypes", "kbudgetpsiinheritance", "kbudgetpsiparentarguments", "kbudgetpsiinitialization"):
        timeout = 330
    elif mode in ("ktypeannotationlookup", "kbudgetreceiverspine", "kbudgetlambdaexpression", "kbudgetnestedlambdas",
                  "kbudgettypedlambdas", "kbudgetdestructuredlambdas", "kbudgetfunctionlambdas",
                  "kbudgetstringtemplates", "kbudgetrawtemplates", "kbudgetqualifiedtemplates", "kbudgetnestedtemplates",
                      "kbudgetpsitemplatelookup"):
        timeout = 210
    elif mode in ("kparameterlookup", "kimportlookup", "kannotationnamelookup", "kquotedlabelmiddle",
                  "kbudgetdefaultedreceiver", "kbudgetconstructedcallreceiver", "kbudgetrenamedcallreceiver",
                  "kbudgetqualifiedcallreceiver"):
        timeout = 180
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return timeout * (3 if mode == "kcompilercompletion" else 2)
    return timeout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mixed-errors-engine", type=Path, help="editor built with the mixed Errors and native highlighter patches")
    parser.add_argument("--compiler", action="store_true", help="also exercise real K2 analysis of an unsaved buffer")
    parser.add_argument("--analysis-api-dir", type=Path, help="run the Analysis API CodeEdit matrix with these pinned jars")
    parser.add_argument("--only", help="run only one configured editor probe by its mode")
    parser.add_argument("--analysis-case", action="append", choices=ANALYSIS_PROBES,
                        help="run only this Analysis API probe; repeat for a group")
    parser.add_argument("--analysis-jobs", type=int, choices=(1, 2), default=1,
                        help="run at most two isolated Analysis API editors at once")
    parser.add_argument("--analysis-suite", action="store_true",
                        help="Run all Analysis API probes and follow-ups. Shared probes run in the compiler job.")
    parser.add_argument("--prepare-analysis-helper", action="store_true",
                        help="compile the Analysis API worker once for this suite")
    parser.add_argument("--analysis-log-dir", type=Path,
                        help="store Analysis API probe logs in a separate directory")
    compiler_sessions = parser.add_mutually_exclusive_group()
    compiler_sessions.add_argument("--compiler-context", action="store_true",
                                   help="run just the Native K2 editor context completion sessions")
    compiler_sessions.add_argument("--skip-compiler-context", action="store_true",
                                   help="run the remaining editor probes when context is checked separately")
    parser.add_argument("--skip-compiler-graph", action="store_true",
                        help="omit the large Native K2 graph when it is checked separately")
    args = parser.parse_args()
    if args.skip_compiler_graph and (not args.skip_compiler_context or args.only):
        parser.error("--skip-compiler-graph requires --skip-compiler-context and the full editor suite")
    if args.compiler_context:
        if not args.compiler or args.only not in (None, "kcompilercompletion") or args.analysis_api_dir is not None:
            parser.error("--compiler-context requires --compiler and only supports kcompilercompletion")
        args.only = "kcompilercompletion"
    if args.skip_compiler_context and not args.compiler:
        parser.error("--skip-compiler-context requires --compiler")
    if args.analysis_api_dir is not None and not args.analysis_api_dir.is_dir():
        parser.error(f"Analysis API jar directory does not exist: {args.analysis_api_dir}")
    if args.analysis_suite and (args.only or args.compiler or args.analysis_case or args.mixed_errors_engine):
        parser.error("--analysis-suite cannot be combined with probe selectors")
    analysis_options = args.analysis_suite or args.analysis_case or args.analysis_jobs != 1 or args.analysis_log_dir or args.prepare_analysis_helper
    if args.analysis_api_dir is None and analysis_options:
        parser.error("Analysis API options require --analysis-api-dir")
    if args.analysis_case and (args.only or args.compiler or args.mixed_errors_engine):
        parser.error("--analysis-case selects only an Analysis API group")
    if args.analysis_log_dir:
        args.analysis_log_dir.mkdir(parents=True, exist_ok=True)
    probes = [
        ("kcompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot", "KOTLIN_COMPLETION_RESULT"),
    ]
    if args.compiler:
        probes.append(("kcompilercompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_COMPILER_COMPLETION_RESULT"))
        probes.append(("kbinaryreferences", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BINARY_REFERENCE_RESULT"))
        probes.append(("kbinaryaliaschain", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BINARY_ALIAS_CHAIN_RESULT"))
        probes.append(("kbinaryparameterizedalias", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BINARY_ALIAS_CHAIN_RESULT"))
        probes.append(("kattachedbarecompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_ATTACHED_BARE_COMPLETION_RESULT"))
    if args.compiler or args.analysis_api_dir is not None:
        probes.append(("kcontextexactcompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_CONTEXT_EXACT_COMPLETION_RESULT"))
        probes.append(("kcontextmembercompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_CONTEXT_MEMBER_COMPLETION_RESULT"))
        probes.append(("kmembervisibilitycompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_MEMBER_VISIBILITY_COMPLETION_RESULT"))
        probes.append(("kobjectextensioncompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_OBJECT_EXTENSION_COMPLETION_RESULT"))
        probes.append(("kboundreceivercompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BOUND_RECEIVER_COMPLETION_RESULT"))
        probes.append(("kintersectioncompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_INTERSECTION_COMPLETION_RESULT"))
        probes.append(("ktypeannotationlookup", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_TYPE_ANNOTATION_LOOKUP_RESULT"))
        probes.append(("ktypeparameterlookup", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_TYPE_PARAMETER_LOOKUP_RESULT"))
        probes.append(("kscopedbindinglookup", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_SCOPED_BINDING_LOOKUP_RESULT"))
        probes.append(("kbackingfieldlookup", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BACKING_FIELD_LOOKUP_RESULT"))
        probes.append(("kthisreceiverlookup", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_THIS_RECEIVER_LOOKUP_RESULT"))
        probes.append(("kthislabellookup", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_THIS_LABEL_LOOKUP_RESULT"))
        probes.append(("kextensionreceiverlookup", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_EXTENSION_RECEIVER_LOOKUP_RESULT"))
        probes.append(("ksuperreceiverlookup", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_SUPER_RECEIVER_LOOKUP_RESULT"))
        probes.append(("kreturnlabellookup", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_RETURN_LABEL_LOOKUP_RESULT"))
        probes.append(("klooplabellookup", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_LOOP_LABEL_LOOKUP_RESULT"))
        probes.append(("kannotationnamelookup", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_ANNOTATION_NAME_LOOKUP_RESULT"))
        probes.append(("kannotationcompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_ANNOTATION_COMPLETION_RESULT"))
        probes.append(("knamedargumentcompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_NAMED_ARGUMENT_COMPLETION_RESULT"))
        probes.append(("kannotationargumentlabels", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_ANNOTATION_ARGUMENT_LABEL_RESULT"))
        probes.append(("kannotationvararglabels", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_ANNOTATION_VARARG_LABEL_RESULT"))
        probes.append(("kquotedlabelmiddle", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_QUOTED_LABEL_MIDDLE_RESULT"))
        probes.append(("kquotedlabelglyphs", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_QUOTED_LABEL_MIDDLE_RESULT"))
        probes.append(("kdelegatedargumentlabels", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_DELEGATED_ARGUMENT_LABEL_RESULT"))
        probes.append(("kinheritedargumentlabels", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_INHERITED_ARGUMENT_LABEL_RESULT"))
        probes.append(("kconstructoraliasargumentlabels", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_CONSTRUCTOR_ALIAS_ARGUMENT_LABEL_RESULT"))
        probes.append(("kannotationpackages", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_ANNOTATION_PACKAGE_RESULT"))
        probes.append(("kimportlookup", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_IMPORT_LOOKUP_RESULT"))
        probes.append(("kbareexpressioncompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BARE_EXPRESSION_COMPLETION_RESULT"))
        probes.append(("kindexedbarepackages", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_INDEXED_BARE_PACKAGE_RESULT"))
        probes.append(("kqualifiedpackagecalls", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_QUALIFIED_PACKAGE_CALL_RESULT"))
        probes.append(("kindexednestedsingletons", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_INDEXED_NESTED_SINGLETON_RESULT"))
        probes.append(("kindexedconstructoraliases", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_INDEXED_CONSTRUCTOR_ALIAS_RESULT"))
    if args.compiler or args.analysis_api_dir is not None:
        probes.append(("kparameterlookup", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_PARAMETER_LOOKUP_RESULT"))
        probes.append(("kfunctionvaluelookup", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_FUNCTION_VALUE_LOOKUP_RESULT"))
    probes.append(("kbudgetgroupedreceiver", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                   "KOTLIN_BUDGET_GROUPED_RECEIVER_RESULT"))
    probes.append(("kbudgetdefaultedreceiver", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                   "KOTLIN_BUDGET_DEFAULTED_RECEIVER_RESULT"))
    probes.append(("kbudgetboundedreceiver", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                   "KOTLIN_BUDGET_BOUNDED_RECEIVER_RESULT"))
    probes.append(("kbudgetgenericreceiver", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                   "KOTLIN_BUDGET_GENERIC_RECEIVER_RESULT"))
    probes.append(("kbudgetwherereceiver", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                   "KOTLIN_BUDGET_WHERE_RECEIVER_RESULT"))
    if args.compiler or args.only == "kcalllambdacompletion":
        probes.append(("kcalllambdacompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_CALL_LAMBDA_COMPLETION_RESULT"))
    if args.only == "kbudgetreceiverspine":
        probes.append(("kbudgetreceiverspine", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_RECEIVER_SPINE_RESULT"))
    if args.only == "kbudgetqualifiedcallreceiver":
        probes.append(("kbudgetqualifiedcallreceiver", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_QUALIFIED_CALL_RECEIVER_RESULT"))
    if args.only == "kbudgetrenamedcallreceiver":
        probes.append(("kbudgetrenamedcallreceiver", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_RENAMED_CALL_RECEIVER_RESULT"))
    if args.only == "kbudgetconstructedcallreceiver":
        probes.append(("kbudgetconstructedcallreceiver", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_CONSTRUCTED_CALL_RECEIVER_RESULT"))
    if args.only == "kbudgetdestructuredlambdas":
        probes.append(("kbudgetdestructuredlambdas", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_DESTRUCTURED_LAMBDAS_RESULT"))
    if args.only == "kbudgetcallbackbodycompletion":
        probes.append(("kbudgetcallbackbodycompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_CALLBACK_BODY_COMPLETION_RESULT"))
    if args.only == "kbudgetinferredcallbacknavigation":
        probes.append(("kbudgetinferredcallbacknavigation", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_INFERRED_CALLBACK_NAVIGATION_RESULT"))
    if args.only == "kbudgetnamedlocalscope":
        probes.append(("kbudgetnamedlocalscope", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_NAMED_LOCAL_SCOPE_RESULT"))
    if args.only == "kbudgetauthoredcallbacknavigation":
        probes.append(("kbudgetauthoredcallbacknavigation", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_AUTHORED_CALLBACK_NAVIGATION_RESULT"))
    if args.only == "kbudgetauthoredcallbackcompletion":
        probes.append(("kbudgetauthoredcallbackcompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_AUTHORED_CALLBACK_COMPLETION_RESULT"))
    if args.only in ("kemptydotcompletion", "kbudgetemptydotcompletion"):
        probes.append((args.only, ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_EMPTY_DOT_COMPLETION_RESULT"))
    if args.only == "kbudgetpsireceivercompletion":
        probes.append(("kbudgetpsireceivercompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_RECEIVER_COMPLETION_RESULT"))
    if args.only == "kbudgetpsireceiverchains":
        probes.append(("kbudgetpsireceiverchains", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_RECEIVER_CHAINS_RESULT"))
    if args.only == "kbudgetpsisourcewrites":
        probes.append(("kbudgetpsisourcewrites", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_SOURCE_WRITES_RESULT"))
    if args.only == "kbudgetpsiinferreddelegates":
        probes.append(("kbudgetpsiinferreddelegates", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_INFERRED_DELEGATES_RESULT"))
    if args.only == "kbudgetpsiinterfacedelegation":
        probes.append(("kbudgetpsiinterfacedelegation", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_INTERFACE_DELEGATION_RESULT"))
    if args.only == "kbudgetpsidelegates":
        probes.append(("kbudgetpsidelegates", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_DELEGATES_RESULT"))
    if args.only == "kbudgetpsigenericowners":
        probes.append(("kbudgetpsigenericowners", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_GENERIC_OWNERS_RESULT"))
    if args.only == "kbudgetpsiinitialization":
        probes.append(("kbudgetpsiinitialization", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_INITIALIZATION_RESULT"))
    if args.only == "kbudgetpsiparentarguments":
        probes.append(("kbudgetpsiparentarguments", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_PARENT_ARGUMENTS_RESULT"))
    if args.only == "kbudgetpsiinheritance":
        probes.append(("kbudgetpsiinheritance", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_INHERITANCE_RESULT"))
    if args.only == "kbudgetpsicontexttypes":
        probes.append(("kbudgetpsicontexttypes", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_CONTEXT_TYPES_RESULT"))
    if args.only == "kbudgetpsieffects":
        probes.append(("kbudgetpsieffects", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_EFFECTS_RESULT"))
    if args.only == "kbudgetpsifunctiontypes":
        probes.append(("kbudgetpsifunctiontypes", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_FUNCTION_TYPES_RESULT"))
    if args.only == "kbudgetpsigenericscope":
        probes.append(("kbudgetpsigenericscope", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_GENERIC_SCOPE_RESULT"))
    if args.only == "kbudgetpsiloopscope":
        probes.append(("kbudgetpsiloopscope", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_LOOP_SCOPE_RESULT"))
    if args.only == "kbudgetpsiwhenscope":
        probes.append(("kbudgetpsiwhenscope", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_WHEN_SCOPE_RESULT"))
    if args.only == "kbudgetpsibranchscope":
        probes.append(("kbudgetpsibranchscope", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_BRANCH_SCOPE_RESULT"))
    if args.only == "kbudgetpsidestructuredscope":
        probes.append(("kbudgetpsidestructuredscope", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_DESTRUCTURED_SCOPE_RESULT"))
    if args.only == "kbudgetpsiarithmetic":
        probes.append(("kbudgetpsiarithmetic", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_ARITHMETIC_RECEIVERS_RESULT"))
    if args.only == "kbudgetpsielvisexit":
        probes.append(("kbudgetpsielvisexit", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_ELVIS_EXIT_RESULT"))
    if args.only == "kbudgetpsielvisreceiver":
        probes.append(("kbudgetpsielvisreceiver", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_ELVIS_RECEIVER_RESULT"))
    if args.only == "kbudgetpsiconditionalreceiver":
        probes.append(("kbudgetpsiconditionalreceiver", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_CONDITIONAL_RECEIVER_RESULT"))
    if args.only == "kbudgetpsitryreceiver":
        probes.append(("kbudgetpsitryreceiver", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_TRY_RECEIVER_RESULT"))
    if args.only in ("kbudgetpsiinferredtry", "kbudgetpsiinferredtrysmall"):
        probes.append((args.only, ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_INFERRED_TRY_RESULT"))
    if args.only == "kbudgetpsimembership":
        probes.append(("kbudgetpsimembership", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_MEMBERSHIP_RESULT"))
    if args.only == "kbudgetpsicomparison":
        probes.append(("kbudgetpsicomparison", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_COMPARISON_RESULT"))
    if args.only == "kbudgetpsidirectcallback":
        probes.append(("kbudgetpsidirectcallback", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_DIRECT_CALLBACK_RESULT"))
    if args.only == "kbudgetpsidelegatemenu":
        probes.append(("kbudgetpsidelegatemenu", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_DELEGATE_MENU_RESULT"))
    if args.only == "kbudgetoverlayisolation":
        probes.append(("kbudgetoverlayisolation", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_OVERLAY_ISOLATION_RESULT"))
    if args.only == "kbudgetpsicallbackresult":
        probes.append(("kbudgetpsicallbackresult", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_CALLBACK_RESULT_RESULT"))
    if args.only == "kbudgetpsiboundresult":
        probes.append(("kbudgetpsiboundresult", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_BOUND_RESULT_RESULT"))
    if args.only == "kbudgetpsiexplicittypes":
        probes.append(("kbudgetpsiexplicittypes", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_EXPLICIT_TYPES_RESULT"))
    if args.only == "kbudgetpsinotnull":
        probes.append(("kbudgetpsinotnull", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_NOT_NULL_RECEIVERS_RESULT"))
    if args.only == "kbudgetpsicasts":
        probes.append(("kbudgetpsicasts", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_CAST_RECEIVERS_RESULT"))
    if args.only == "kbudgetpsiindexedread":
        probes.append(("kbudgetpsiindexedread", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_INDEXED_READ_RESULT"))
    if args.only == "kbudgetpsiindexedupdate":
        probes.append(("kbudgetpsiindexedupdate", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_INDEXED_UPDATE_RESULT"))
    if args.only == "kbudgetpsibranchlocal":
        probes.append(("kbudgetpsibranchlocal", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_BRANCH_LOCAL_RESULT"))
    if args.only == "kbudgetpsiquallocal":
        probes.append(("kbudgetpsiquallocal", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_QUAL_LOCAL_RESULT"))
    if args.only == "kbudgetpsiinferredlocals":
        probes.append(("kbudgetpsiinferredlocals", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_INFERRED_LOCALS_RESULT"))
    if args.only == "kbudgetpsiordinaryscope":
        probes.append(("kbudgetpsiordinaryscope", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_ORDINARY_SCOPE_RESULT"))
    if args.only == "kbudgetpsicatchscope":
        probes.append(("kbudgetpsicatchscope", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_CATCH_SCOPE_RESULT"))
    if args.only == "kbudgetpsifunctionscope":
        probes.append(("kbudgetpsifunctionscope", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_FUNCTION_SCOPE_RESULT"))
    if args.only == "kbudgetpsitemplatelookup":
        probes.append(("kbudgetpsitemplatelookup", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_PSI_TEMPLATE_LOOKUP_RESULT"))
    if args.only == "kbudgetnestedtemplates":
        probes.append(("kbudgetnestedtemplates", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_NESTED_TEMPLATES_RESULT"))
    if args.only == "kbudgetqualifiedtemplates":
        probes.append(("kbudgetqualifiedtemplates", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_QUALIFIED_TEMPLATES_RESULT"))
    if args.only == "kbudgetrawtemplates":
        probes.append(("kbudgetrawtemplates", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_RAW_TEMPLATES_RESULT"))
    if args.only == "kbudgetstringtemplates":
        probes.append(("kbudgetstringtemplates", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_STRING_TEMPLATES_RESULT"))
    if args.only == "kbudgetfunctionlambdas":
        probes.append(("kbudgetfunctionlambdas", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_FUNCTION_LAMBDAS_RESULT"))
    if args.only == "kbudgettypedlambdas":
        probes.append(("kbudgettypedlambdas", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_TYPED_LAMBDAS_RESULT"))
    if args.only == "kbudgetnestedlambdas":
        probes.append(("kbudgetnestedlambdas", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_NESTED_LAMBDAS_RESULT"))
    if args.only == "kbudgetlambdaexpression":
        probes.append(("kbudgetlambdaexpression", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_LAMBDA_EXPRESSION_RESULT"))
    if args.only == "kbudgetcallarguments":
        probes.append(("kbudgetcallarguments", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_CALL_ARGUMENTS_RESULT"))
    if args.only == "kbudgetinlinebound":
        probes.append(("kbudgetinlinebound", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_INLINE_BOUND_RESULT"))
    budget_references = {
        "kbudgetcallablereference": "KOTLIN_BUDGET_CALLABLE_REFERENCE_RESULT",
        "kbudgetlocalcallablereference": "KOTLIN_BUDGET_LOCAL_CALLABLE_REFERENCE_RESULT",
        "kbudgetaliascallablereference": "KOTLIN_BUDGET_ALIAS_CALLABLE_REFERENCE_RESULT",
        "kbudgetexternalcallablereference": "KOTLIN_BUDGET_EXTERNAL_CALLABLE_REFERENCE_RESULT",
        "kbudgetchaincallablereference": "KOTLIN_BUDGET_CHAIN_CALLABLE_REFERENCE_RESULT",
        "kbudgethopsreference": "KOTLIN_BUDGET_HOPS_REFERENCE_RESULT",
        "kbudgetgenerichopsreference": "KOTLIN_BUDGET_GENERIC_HOPS_REFERENCE_RESULT",
        "kbudgetpackagehopsreference": "KOTLIN_BUDGET_PACKAGE_HOPS_REFERENCE_RESULT",
        "kbudgetpermutedhopsreference": "KOTLIN_BUDGET_PERMUTED_HOPS_REFERENCE_RESULT",
        "kbudgetfixedhopsreference": "KOTLIN_BUDGET_FIXED_HOPS_REFERENCE_RESULT",
        "kbudgetwrappedhopsreference": "KOTLIN_BUDGET_WRAPPED_HOPS_REFERENCE_RESULT",
        "kbudgetcustomhopsreference": "KOTLIN_BUDGET_CUSTOM_HOPS_REFERENCE_RESULT",
        "kbudgetmappedhopsreference": "KOTLIN_BUDGET_MAPPED_HOPS_REFERENCE_RESULT",
        "kbudgetnestedhopsreference": "KOTLIN_BUDGET_NESTED_HOPS_REFERENCE_RESULT",
        "kbudgetgraphhopsreference": "KOTLIN_BUDGET_GRAPH_HOPS_REFERENCE_RESULT",
        "kbudgetqualifiedaliasreference": "KOTLIN_BUDGET_QUALIFIED_ALIAS_REFERENCE_RESULT",
        "kbudgetqualifiedaliaschain": "KOTLIN_BUDGET_QUALIFIED_ALIAS_CHAIN_RESULT",
        "kbudgetmultilinealiaschain": "KOTLIN_BUDGET_MULTILINE_ALIAS_CHAIN_RESULT",
        "kbudgetdefaultcollectionchain": "KOTLIN_BUDGET_DEFAULT_COLLECTION_CHAIN_RESULT",
        "kbudgetimportedcollectionchain": "KOTLIN_BUDGET_IMPORTED_COLLECTION_CHAIN_RESULT",
        "kbudgetrenamedcollectionchain": "KOTLIN_BUDGET_RENAMED_COLLECTION_CHAIN_RESULT",
        "kbudgetrenamedfunctionchain": "KOTLIN_BUDGET_RENAMED_FUNCTION_CHAIN_RESULT",
        "kbudgetcombinedrenamedchain": "KOTLIN_BUDGET_COMBINED_RENAMED_CHAIN_RESULT",
        "kbudgetrootfunctionchain": "KOTLIN_BUDGET_ROOT_FUNCTION_CHAIN_RESULT",
        "kbudgetrenamedexpectedalias": "KOTLIN_BUDGET_RENAMED_EXPECTED_ALIAS_RESULT",
        "kbudgetgenericcallablereference": "KOTLIN_BUDGET_GENERIC_CALLABLE_REFERENCE_RESULT",
        "kbudgetboundcallablereference": "KOTLIN_BUDGET_BOUND_CALLABLE_REFERENCE_RESULT",
        "kbudgetlocalboundreference": "KOTLIN_BUDGET_LOCAL_BOUND_REFERENCE_RESULT",
        "kbudgetinferredreceiver": "KOTLIN_BUDGET_INFERRED_RECEIVER_RESULT",
        "kbudgetclassifierreference": "KOTLIN_BUDGET_CLASSIFIER_REFERENCE_RESULT",
        "kbudgetqualifiedclassifierreference": "KOTLIN_BUDGET_QUALIFIED_CLASSIFIER_REFERENCE_RESULT",
        "kbudgetrenamedclassifierreference": "KOTLIN_BUDGET_RENAMED_CLASSIFIER_REFERENCE_RESULT",
        "kbudgetaliasreceiverreference": "KOTLIN_BUDGET_ALIAS_RECEIVER_REFERENCE_RESULT",
        "kbudgettypedreferenceinitializer": "KOTLIN_BUDGET_TYPED_REFERENCE_INITIALIZER_RESULT",
    }
    if args.only in budget_references:
        probes.append((args.only, ROOT / "tools/Godot.app/Contents/MacOS/Godot", budget_references[args.only]))
    if args.only == "kbudgetexternalalias":
        probes.append(("kbudgetexternalalias", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_EXTERNAL_ALIAS_RESULT"))
    if args.only == "kbudgetinlinefunctionbound":
        probes.append(("kbudgetinlinefunctionbound", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_BUDGET_INLINE_FUNCTION_BOUND_RESULT"))
    if args.analysis_api_dir is not None:
        if args.analysis_suite:
            probes.clear()
        probes.extend((mode, ROOT / "tools/Godot.app/Contents/MacOS/Godot", markers[0])
                      for mode, markers in ANALYSIS_PROBES.items())
    if args.mixed_errors_engine:
        engine = args.mixed_errors_engine.resolve()
        probes.extend([
            ("kmixederrors", engine, "KOTLIN_MIXED_ERRORS_RESULT"),
            ("knativehighlight", engine, "KOTLIN_NATIVE_HIGHLIGHT_RESULT"),
        ])
    if args.only:
        if args.only not in {mode for mode, _, _ in probes}:
            parser.error(f"{args.only} is not enabled by the selected options")
        probes = [probe for probe in probes if probe[0] == args.only]
    if args.analysis_case:
        selected = set(args.analysis_case)
        probes = [probe for probe in probes if probe[0] in selected]
    if args.skip_compiler_graph:
        probes = [probe for probe in probes if probe[0] != "kcompilercompletion"]
    source_modes = ("kbudgetcallbackbodycompletion", "kbudgetinferredcallbacknavigation", "kbudgetnamedlocalscope", "kbudgetauthoredcallbacknavigation", "kbudgetauthoredcallbackcompletion", "kemptydotcompletion", "kbudgetemptydotcompletion", "kbudgetpsireceivercompletion", "kbudgetpsireceiverchains", "kbudgetpsisourcewrites", "kbudgetpsiinferreddelegates", "kbudgetpsiinterfacedelegation", "kbudgetpsidelegates", "kbudgetpsigenericowners", "kbudgetpsiinitialization", "kbudgetpsiinheritance", "kbudgetpsiparentarguments", "kbudgetpsicontexttypes", "kbudgetpsieffects", "kbudgetpsifunctiontypes", "kbudgetpsigenericscope", "kbudgetpsiloopscope", "kbudgetpsiwhenscope", "kbudgetpsibranchscope", "kbudgetpsiordinaryscope", "kbudgetpsiarithmetic", "kbudgetpsielvisexit", "kbudgetpsielvisreceiver", "kbudgetpsiconditionalreceiver", "kbudgetpsitryreceiver", "kbudgetpsiinferredtry", "kbudgetpsiinferredtrysmall", "kbudgetpsimembership", "kbudgetpsicomparison", "kbudgetpsidirectcallback", "kbudgetpsidelegatemenu", "kbudgetoverlayisolation", "kbudgetpsicallbackresult", "kbudgetpsiboundresult", "kbudgetpsinotnull", "kbudgetpsiexplicittypes", "kbudgetpsicasts", "kbudgetpsiindexedread", "kbudgetpsiindexedupdate", "kbudgetpsibranchlocal", "kbudgetpsiquallocal", "kbudgetpsiinferredlocals", "kbudgetpsidestructuredscope", "kbudgetpsifunctionscope", "kbudgetpsicatchscope", "kbudgetpsitemplatelookup", "kbudgetnestedtemplates", "kbudgetqualifiedtemplates", "kbudgetrawtemplates", "kbudgetstringtemplates", "kbudgetfunctionlambdas", "kbudgetdestructuredlambdas", "kbudgettypedlambdas", "kbudgetnestedlambdas", "kbudgetlambdaexpression", "kbudgetreceiverspine", "kbudgetqualifiedcallreceiver", "kbudgetrenamedcallreceiver", "kbudgetconstructedcallreceiver", "kbudgetcallarguments", "kbudgetgroupedreceiver", "kbudgetdefaultedreceiver", "kbudgetboundedreceiver", "kbudgetgenericreceiver", "kbudgetwherereceiver", "kbudgetinlinebound", "kbudgetinlinefunctionbound", "kbudgetexternalalias", *budget_references, "kparameterlookup", "kfunctionvaluelookup", "kbinaryreferences", "kbinaryaliaschain", "kbinaryparameterizedalias", "ktypeannotationlookup", "ktypeparameterlookup", "kscopedbindinglookup", "kbackingfieldlookup", "kthisreceiverlookup", "kthislabellookup", "kextensionreceiverlookup", "ksuperreceiverlookup", "kreturnlabellookup", "klooplabellookup", "kbareexpressioncompletion", "kindexedbarepackages", "kcalllambdacompletion", "kqualifiedpackagecalls", "kindexednestedsingletons", "kindexedconstructoraliases",
                    "kannotationnamelookup", "kannotationcompletion", "kannotationpackages", "knamedargumentcompletion", "kannotationargumentlabels", "kannotationvararglabels", "kquotedlabelmiddle", "kquotedlabelglyphs", "kdelegatedargumentlabels", "kinheritedargumentlabels", "kconstructoraliasargumentlabels", "kimportlookup", "kattachedbarecompletion",
                    "kcontextexactcompletion", "kcontextmembercompletion", "kmembervisibilitycompletion", "kobjectextensioncompletion", "kboundreceivercompletion", "kintersectioncompletion")
    def run_probe(probe, helper_env):
        mode, source_engine, marker = probe
        started = time.monotonic()
        analysis = mode in ANALYSIS_PROBES
        log_name = "kcompilercompletion-context" if args.compiler_context else mode
        log_dir = args.analysis_log_dir if analysis and args.analysis_log_dir else ROOT / "logs/development"
        log = log_dir / f"{log_name}.log"
        with tempfile.TemporaryDirectory(prefix="godot-kotlin-editor-tooling-") as directory:
            scratch = Path(directory)
            if analysis or mode in ("kcompletion", "kcompilercompletion", *source_modes):
                app = scratch / "Godot.app"
                subprocess.run(["cp", "-cR", source_engine.parents[2], app], check=True)
                engine = app / "Contents/MacOS/Godot"
            else:
                engine = scratch / "Godot"
                shutil.copy2(source_engine, engine)
            (scratch / "_sc_").touch()
            project = scratch / "project"
            if analysis or mode in source_modes:
                prepare_analysis_project(project)
                if mode in ("kbudgetauthoredcallbacknavigation", "kbudgetnamedlocalscope",
                            "kbudgetinferredcallbacknavigation", "kbudgetcallbackbodycompletion"):
                    sources = project / "scripts"
                    (sources / "chain_middle.kt").unlink()
                    for index in range(260):
                        (sources / f"CallbackFiller{index:03}.kt").write_text(
                            f"package proof.cbnav.user\nclass CallbackFiller{index:03}\n")
                    for name, content in {
                        "CallbackModels": """package proof.cbnav.model
class CallbackTopic(val label: CallbackLabel) {
    val menuItemTopic: String = "topic"
    private val menuItemHidden: String = "hidden"
}
class CallbackPolicy(val enabled: Boolean, val other: OtherCallbackLabel) {
    val menuItemWrong: String = "wrong"
}
class CallbackTicket
data class CallbackInput(val label: CallbackLabel, val policy: CallbackPolicy)
class CallbackRenderer {
    fun visitPair(topic: CallbackTopic, policy: CallbackPolicy, body: (CallbackInput) -> String): String =
        body(CallbackInput(topic.label, policy))
    fun visit(topic: CallbackTopic, policy: CallbackPolicy, body: (CallbackTopic, CallbackPolicy) -> String): String =
        body(topic, policy)
    fun <T> visitTyped(input: T, policy: CallbackPolicy, body: (T, CallbackPolicy) -> String): String =
        body(input, policy)
    fun inspect(topic: CallbackTopic, body: (CallbackTopic) -> String): String = body(topic)
    fun withLabel(topic: CallbackTopic, body: CallbackTopic.() -> String): String = topic.body()
}
""",
                        "CallbackLabel": """package proof.cbnav.model
class CallbackLabel {
    val caption: String = "first"
    val menuItemLabel: String = "label"
    private val secret = "hidden"
    fun render(value: Int): String = value.toString()
    fun render(value: String): String = value
}
""",
                        "OtherCallbackLabel": """package proof.cbnav.model
class OtherCallbackLabel {
    val caption: String = "other"
    fun render(value: String): String = value
}
""",
                        "ZCallbackImportedConsumer": """package proof.cbnav.bridge
import proof.cbnav.model.*
fun routeCallback(topic: CallbackTopic, policy: CallbackPolicy,
                  body: (CallbackTopic, CallbackPolicy) -> String): String = body(topic, policy)
""",
                        "ACallbackBroad": """package proof.cbnav.dispatch
fun Any.choose(value: Any): String = "broad"
""",
                        "ZCallbackNarrow": """package proof.cbnav.dispatch
import proof.cbnav.model.CallbackLabel
import proof.cbnav.model.CallbackTicket
context(ticket: CallbackTicket)
fun CallbackLabel.choose(value: Int): String = render(value)
""",
                    }.items():
                        (sources / f"{name}.kt").write_text(content)
                    if mode == "kbudgetcallbackbodycompletion":
                        (sources / "ZCallbackBodyNarrow.kt").write_text("""package proof.cbnav.nearest
import proof.cbnav.model.*
fun CallbackRenderer.review(input: CallbackTopic, body: (CallbackTopic) -> String): String = body(input)
""")
                        (sources / "ACallbackBodyBroad.kt").write_text("""package proof.cbnav.dispatch
import proof.cbnav.model.*
fun CallbackRenderer.review(input: Any, body: (CallbackPolicy) -> String): String = error("broader")
""")
                        (sources / "ZCallbackBodyOptions.kt").write_text("""package proof.cbnav.dispatch
import proof.cbnav.model.*
context(ticket: CallbackTicket)
fun CallbackTopic.menuItemExtension(): String = menuItemTopic
private fun CallbackTopic.menuItemPrivate(): String = menuItemTopic
""")
                elif mode in ("kbudgetauthoredcallbackcompletion", "kbudgetauthoredcallbacknavigation"):
                    sources = project / "scripts"
                    (sources / "chain_middle.kt").unlink()
                    for index in range(260):
                        (sources / f"CallbackFiller{index:03}.kt").write_text(
                            f"package proof.callback.noise\nclass CallbackFiller{index:03}\n")
                    (sources / "CallbackModels.kt").write_text("""package proof.callback.model
class Preview
class Topic(val text: String)
class Policy(val enabled: Boolean)
class TextTicket(val prefix: String)
class WrongTicket
""")
                    (sources / "ACallbackOptions.kt").write_text("""package proof.callback.menu
import proof.callback.model.*
context(ticket: TextTicket)
fun Preview.callbackMenuBound(topic: Topic, policy: Policy, finish: (Topic, Policy) -> String): String =
    ticket.prefix + finish(topic, policy)
fun Preview.callbackMenuFree(topic: Topic, policy: Policy, finish: (Topic, Policy) -> String): String =
    finish(topic, policy)
context(wrong: WrongTicket)
fun Preview.callbackMenuWrong(topic: Topic, policy: Policy, finish: (Topic, Policy) -> String): String =
    finish(topic, policy)
fun Preview.callbackMenuIncompatible(topic: Topic, policy: Policy, finish: (Topic, Int) -> String): String =
    finish(topic, 9)
""")
                    (sources / "ZCallbackSecondary.kt").write_text("""package proof.callback.menu
import proof.callback.model.*
fun Preview.callbackMenuSecondary(topic: Topic, policy: Policy, finish: (Topic, Policy) -> String): String =
    finish(topic, policy)
""")
                elif mode in ("kemptydotcompletion", "kbudgetemptydotcompletion"):
                    sources = project / "scripts"
                    (sources / "chain_middle.kt").unlink()
                    (sources / "EmptyReceiver.kt").write_text("""package proof.empty.model
class EmptyLeaf {
    val a155Caption: String = "caption"
    fun b155Render(): String = a155Caption
    private val d155Hidden = "hidden"
}
class EmptyCell<T>(val leaf: T)
class EmptyState<T>(private val initial: T) {
    val cached by lazy { EmptyCell(initial) }
}
""")
                    (sources / "ZEmptyVisible.kt").write_text("""package proof.empty.more
import proof.empty.model.EmptyLeaf
fun EmptyLeaf.c155Extension(): String = a155Caption
private fun EmptyLeaf.d155PrivateExtension(): String = "hidden"
""")
                    if mode == "kbudgetemptydotcompletion":
                        for index in range(260):
                            (sources / f"EmptyFiller{index:03}.kt").write_text(
                                f"package proof.empty.noise\nclass EmptyFiller{index:03}\n")
                elif mode in ("kbudgetgroupedreceiver", "kbudgetdefaultedreceiver", "kbudgetboundedreceiver",
                            "kbudgetgenericreceiver", "kbudgetwherereceiver", "kbudgetinlinebound",
                            "kbudgetinlinefunctionbound", "kbudgetexternalalias"):
                    budget = project / "scripts"
                    for index in range(260):
                        (budget / f"BudgetFiller{index:03}.kt").write_text(
                            f"package proof.grouped\nfun unrelatedBudget{index:03}() = {index}\n")
                    declarations = budget
                    if mode == "kbudgetexternalalias":
                        declarations = scratch / "authorized-workspace"
                        declarations.mkdir()
                        (declarations / "Unused.kt").write_text("package proof.grouped\nobject ZUnused\n")
                        (declarations / "ZZOmittedAlias.kt").write_text(
                            "package proof.grouped\n// " + "x" * 16_384 + "\nobject ZOmittedAlias\n")
                    (declarations / "ZGroupedBudgetPick.kt").write_text(
                        "package proof.grouped\n"
                        "open class ZGroupedBudgetPick {\n"
                        "    fun budgetPick(input: Int): Int = input\n"
                        "    fun budgetPick(input: String): Int = input.length\n"
                        "}\n"
                        "fun budgetFactory(value: ZGroupedBudgetPick) = value\n")
                    if mode in ("kbudgetgenericreceiver", "kbudgetwherereceiver", "kbudgetinlinebound", "kbudgetinlinefunctionbound"):
                        (budget / "ZGroupedBudgetGeneric.kt").write_text(
                            "package proof.grouped\n"
                            "open class ZGroupedBudgetGeneric<T> {\n"
                            "    fun budgetPick(input: Int): Int = input\n"
                            "    fun budgetPick(input: T): Int = 7\n"
                            "}\n"
                            "fun <T> genericFactory(value: ZGroupedBudgetGeneric<T>) = value\n")
                        (budget / "ZGroupedBudgetPayload.kt").write_text(
                            "package proof.grouped\nclass ZGroupedBudgetPayload\n")
                        (budget / "ZLateType.kt").write_text("package proof.grouped\n// " + "x" * 16_384
                                                             + "\nclass ZLateType\n")
                    if mode == "kbudgetboundedreceiver":
                        (budget / "ZGroupedBudgetOther.kt").write_text(
                            "package proof.grouped\n"
                            "interface ZGroupedBudgetOther {\n"
                            "    fun budgetPick(input: Double): Int\n"
                            "}\n")
                elif mode == "kbudgetreceiverspine":
                    sources = project / "scripts"
                    (sources / "chain_middle.kt").unlink()
                    for index in range(260):
                        (sources / f"SpineFiller{index:03}.kt").write_text(
                            f"package proof.spine\nfun unusedSpine{index:03}() = {index}\n")
                    fixtures = {
                        "AFactoryString": "fun makeSpineLeaf(text: String): OtherLeaf = OtherLeaf()",
                        "LeafBase": "open class LeafBase { fun spinePick(value: String): Int = value.length }",
                        "SpineLeaf": "class SpineLeaf : LeafBase() { fun spinePick(value: Int): Int = value }",
                        "SpineMiddle": "class SpineMiddle(val child: SpineLeaf = SpineLeaf())",
                        "SpineHolder": ("class SpineHolder(val child: SpineLeaf = SpineLeaf(), val nested: SpineMiddle = SpineMiddle()) {\n"
                                        "    val implicit = SpineLeaf()\n"
                                        "}"),
                        "OtherLeaf": "class OtherLeaf { fun spinePick(value: Boolean): Int = 17 }",
                        "SpineExtension": "fun SpineLeaf.spinePick(value: Boolean): Int = if (value) 1 else 0",
                        "ZFactoryInt": "fun makeSpineLeaf(number: Int): SpineLeaf = SpineLeaf()",
                        "ZFactoryIdentity": "fun plainIdentity(value: SpineLeaf) = value",
                        "ZFactoryOpaque": "fun opaqueSpine() = makeSpineLeaf(0)",
                    }
                    for name, declaration in fixtures.items():
                        (sources / f"{name}.kt").write_text(f"package proof.spine\n{declaration}\n")
                elif mode in ("kbudgetconstructedcallreceiver", "kbudgetrenamedcallreceiver",
                              "kbudgetqualifiedcallreceiver"):
                    sources = project / "scripts"
                    (sources / "chain_middle.kt").unlink()
                    for index in range(260):
                        (sources / f"ConstructorFiller{index:03}.kt").write_text(
                            f"package proof.constructed\nfun unusedConstructor{index:03}() = {index}\n")
                    (sources / "ReceiverOwner.kt").write_text("""package proof.constructed
class BudgetConstructedReceiver(val label: String = "fixture") {
    constructor(age: Int) : this(age.toString())
    fun constructedPick(value: Int): Int = value
    fun constructedPick(value: String): Int = value.length
}
""")
                    (sources / "ReceiverExtension.kt").write_text("""package proof.constructed
fun BudgetConstructedReceiver.constructedPick(value: Boolean): Int = if (value) 1 else 0
""")
                    (sources / "OtherReceiver.kt").write_text("""package proof.constructed
class OtherReceiver { fun constructedPick(value: Int): Int = value + 1 }
""")
                    if mode == "kbudgetqualifiedcallreceiver":
                        (sources / "ReboundRoot.kt").write_text("""package proof.constructed
class ReboundRoot(val constructed: ReboundNamespace = ReboundNamespace())
class ReboundNamespace {
    fun BudgetConstructedReceiver(): OtherReceiver = OtherReceiver()
}
""")
                    if mode == "kbudgetrenamedcallreceiver":
                        (sources / "ImportedFactory.kt").write_text(
                            "package proof.constructed\nfun makeOtherReceiver(): OtherReceiver = OtherReceiver()\n")
                elif mode == "kbudgetpsiexplicittypes":
                    sources = project / "scripts"
                    for index in range(769):
                        (sources / f"ExplicitTypeDecoy{index:03}.kt").write_text(
                            f"package proof.explicittypes\nfun unusedExplicitType{index:03}() = {index}\n")
                    declarations = {
                        "GenericModels": "class GenericReceiver\nclass GenericKey",
                        "GenericWrong": "class GenericWrong { fun typedRank(value: Int): Int = 0 }",
                        "AGenericBroad": (
                            "fun <T> GenericReceiver.pickTyped(key: Any): GenericWrong = GenericWrong()\n"
                            "fun <T> makeTyped(key: Any): GenericWrong = GenericWrong()"),
                        "ZGenericNarrow": (
                            "fun <T> GenericReceiver.pickTyped(key: GenericKey): T = error(\"fixture\")\n"
                            "fun <T> makeTyped(key: GenericKey): T = error(\"fixture\")"),
                    }
                    for name, source in declarations.items():
                        (sources / (name + ".kt")).write_text("package proof.explicittypes\n" + source + "\n")
                    (sources / "GenericExact.kt").write_text(
                        "package proof.explicitresult\nclass GenericExact {\n"
                        "    fun typedRank(value: Int): Int = value\n"
                        "    fun typedRank(value: Any): Int = 3\n}\n")
                elif mode in ("kbudgetcallarguments", "kbudgetlambdaexpression", "kbudgetnestedlambdas",
                              "kbudgettypedlambdas", "kbudgetdestructuredlambdas", "kbudgetfunctionlambdas",
                              "kbudgetstringtemplates", "kbudgetrawtemplates", "kbudgetqualifiedtemplates", "kbudgetnestedtemplates",
                              "kbudgetpsitemplatelookup", "kbudgetpsicatchscope", "kbudgetpsifunctionscope", "kbudgetpsiordinaryscope", "kbudgetpsiarithmetic", "kbudgetpsielvisexit", "kbudgetpsielvisreceiver", "kbudgetpsiconditionalreceiver", "kbudgetpsitryreceiver", "kbudgetpsiinferredtry", "kbudgetpsiinferredtrysmall", "kbudgetpsimembership", "kbudgetpsicomparison", "kbudgetpsidirectcallback", "kbudgetpsidelegatemenu", "kbudgetoverlayisolation", "kbudgetpsicallbackresult", "kbudgetpsiboundresult", "kbudgetpsinotnull", "kbudgetpsicasts", "kbudgetpsiindexedread", "kbudgetpsiindexedupdate", "kbudgetpsibranchlocal", "kbudgetpsiquallocal", "kbudgetpsiinferredlocals", "kbudgetpsidestructuredscope", "kbudgetpsibranchscope", "kbudgetpsiwhenscope", "kbudgetpsiloopscope", "kbudgetpsigenericscope", "kbudgetpsifunctiontypes", "kbudgetpsieffects", "kbudgetpsicontexttypes", "kbudgetpsiinheritance", "kbudgetpsiparentarguments", "kbudgetpsiinitialization", "kbudgetpsigenericowners", "kbudgetpsidelegates", "kbudgetpsiinterfacedelegation", "kbudgetpsiinferreddelegates", "kbudgetpsisourcewrites", "kbudgetpsireceiverchains", "kbudgetpsireceivercompletion"):
                    sources = project / "scripts"
                    if mode != "kbudgetoverlayisolation":
                        (sources / "chain_middle.kt").unlink()
                    for index in range(260):
                        (sources / f"CallFiller{index:03}.kt").write_text(
                            f"package proof.arguments\nfun unusedCall{index:03}() = {index}\n")
                    fixtures = {
                        "ArgumentPayload": "class ArgumentPayload",
                        "AGenericString": "fun <T> budgetInvoke(payload: String): Int = payload.length",
                        "ZGenericInt": "fun <T> budgetInvoke(payload: Int): Int = payload",
                        "ALambdaInt": "fun budgetLambda(body: Int): Int = body",
                        "ZLambdaOnly": "fun budgetLambda(body: () -> Int): Int = body()",
                        "ZLambdaPaired": "fun budgetLambda(payload: Int, body: (Int) -> Int): Int = body(payload)",
                        "ZLambdaHelper": "fun deriveArgument(value: Int): Int = value",
                    }
                    if mode != "kbudgetcallarguments":
                        fixtures.update({
                            "ArgumentHolder": "class ArgumentHolder(val values: List<Int>)",
                            "ArgumentPack": "class ArgumentPack(val value: Int) { operator fun get(index: Int): Int = value + index }",
                            "HolderFactory": "fun holderArgument(value: Int): ArgumentHolder? = ArgumentHolder(listOf(value))",
                            "ArgumentPackFactory": "fun packedArgument(value: Int): ArgumentPack = ArgumentPack(value)",
                            "ZArgumentPlus": "operator fun ArgumentPack.plus(other: ArgumentPack): ArgumentPack = ArgumentPack(value + other.value)",
                            "ArgumentCaptured": "var mutableArgument = 7\nval cachedArgument = 3",
                        })
                    if mode == "kbudgetnestedlambdas":
                        fixtures["ZWithArgument"] = (
                            "fun withArgument(body: (Int) -> Int): Int = body(3)\n"
                            "fun withArgument(seed: Int, body: (Int) -> Int): Int = body(seed)\n"
                            "fun withArgument(seed: String): Int = seed.length")
                    if mode == "kbudgettypedlambdas":
                        (sources / "ZVisibleInput.kt").write_text("package proof.typed\nclass VisibleInput(val value: Int)\n")
                        (sources / "HiddenInput.kt").write_text("package proof.typed\nprivate class HiddenInput(val value: Int)\n")
                        (sources / "CompetingInput.kt").write_text("package proof.alternate\nclass VisibleInput(val value: String)\n")
                        fixtures["ZTypedProducers"] = (
                            "import proof.typed.VisibleInput\n"
                            "fun withInput(body: (VisibleInput) -> Int): Int = body(VisibleInput(3))\n"
                            "fun withInput(name: String): Int = name.length\n"
                            "fun withValues(body: (List<VisibleInput?>) -> Int): Int = body(listOf(VisibleInput(3), null))")
                    if mode == "kbudgetdestructuredlambdas":
                        fixtures.update({
                            "ZInputPair": "data class InputPair(val first: Int, val second: Int)",
                            "ZInputPacket": "class InputPacket(val value: Int)",
                            "ZPairProducers": (
                                "fun withPair(body: (InputPair) -> Int): Int = body(InputPair(1, 2))\n"
                                "fun withPairs(body: (InputPair, InputPair) -> Int): Int = "
                                "body(InputPair(1, 2), InputPair(3, 4))\n"
                                "fun withPacket(body: (InputPacket) -> Int): Int = body(InputPacket(5))"),
                            "ZPacketFirst": "operator fun InputPacket.component1(): Int = value",
                            "ZPacketSecond": "operator fun InputPacket.component2(): Int = value + 1",
                            "APacketFallbackSecond": "operator fun Any.component2(): Int = 0",
                        })
                    if mode == "kbudgetfunctionlambdas":
                        (sources / "ZCallbackInput.kt").write_text(
                            "package proof.callback\nclass CallbackInput(val value: Int)\n")
                        (sources / "HiddenCallback.kt").write_text(
                            "package proof.callback\nprivate class HiddenCallback(val value: Int)\n")
                        (sources / "CompetingCallback.kt").write_text(
                            "package proof.alternate\nclass CallbackInput(val value: String)\n")
                        fixtures["ZCallbackProducers"] = (
                            "import proof.callback.CallbackInput\n"
                            "fun withCallback(body: ((CallbackInput) -> Int) -> Int): Int = body { it.value }\n"
                            "fun withReceiver(body: (CallbackInput.() -> Int) -> Int): Int = body { value }\n"
                            "fun withNested(body: ((((CallbackInput) -> Int) -> Int)?) -> Int): Int = body(null)")
                    if mode in ("kbudgetstringtemplates", "kbudgetrawtemplates", "kbudgetqualifiedtemplates", "kbudgetnestedtemplates",
                              "kbudgetpsitemplatelookup"):
                        fixtures.update({
                            "ZStringTemplate": "fun budgetTemplate(text: String): Int = text.length",
                            "ATemplateInt": "fun budgetTemplate(text: Int): Int = text",
                            "ZTemplateProducer": "fun templateRender(value: Int): Int = value * 2",
                            "ZTemplateBroad": "fun templateRender(value: Any): Int = 0",
                            "ZTemplateLabel": "val templateLabel: String = \"visible\"",
                            "ZTextWithInput": "fun withText(body: (Int) -> String): Int = body(3).length",
                        })
                    if mode in ("kbudgetqualifiedtemplates", "kbudgetnestedtemplates",
                              "kbudgetpsitemplatelookup"):
                        (sources / "ZQualifiedTemplate.kt").write_text(
                            "package proof.foreign\nfun templateQualified(value: Int): Int = value * 2\n")
                        (sources / "ZQualifiedTemplateBroad.kt").write_text(
                            "package proof.foreign\nfun templateQualified(value: Any): Int = 0\n")
                        (sources / "ZQualifiedLabel.kt").write_text(
                            "package proof.foreign\nfun queryLabel(): String? = \"found\"\n")
                        fixtures.update({
                            "ZTemplateBox": "class TemplateBox(val width: Int)",
                            "ZTemplateFormat": "fun TemplateBox.format(value: Int): Int = width + value",
                        })
                    if mode in ("kbudgetpsifunctionscope", "kbudgetpsiordinaryscope", "kbudgetpsibranchscope", "kbudgetpsiwhenscope", "kbudgetpsiloopscope", "kbudgetpsigenericscope", "kbudgetpsifunctiontypes", "kbudgetpsieffects", "kbudgetpsicontexttypes", "kbudgetpsiinheritance", "kbudgetpsiparentarguments", "kbudgetpsiinitialization", "kbudgetpsigenericowners", "kbudgetpsidelegates", "kbudgetpsiinterfacedelegation", "kbudgetpsiinferreddelegates", "kbudgetpsisourcewrites", "kbudgetpsireceiverchains"):
                        (sources / "ZLexicalModel.kt").write_text(
                            "package proof.lexical\nclass LexicalItem(val label: String) {\n"
                            "fun rank(value: Int): Int = value\n"
                            "fun rank(value: Any): Int = 0\n}\n"
                            "private fun LexicalItem.hidden(value: Int): Int = value\n")
                        (sources / "ZLexicalDecorator.kt").write_text(
                            "package proof.lexical\nfun LexicalItem.decorate(value: Int): Int = value\n")
                        (sources / "ALexicalDecoratorBroad.kt").write_text(
                            "package proof.lexical\nfun LexicalItem.decorate(value: Any): Int = 0\n")
                        (sources / "ZLocalCaption.kt").write_text(
                            "package proof.lexical\nval importedCaption: String = \"external\"\n")
                    if mode in ("kbudgetpsiordinaryscope", "kbudgetpsibranchscope", "kbudgetpsiwhenscope", "kbudgetpsiloopscope", "kbudgetpsigenericscope", "kbudgetpsifunctiontypes", "kbudgetpsieffects", "kbudgetpsicontexttypes", "kbudgetpsiinheritance", "kbudgetpsiparentarguments", "kbudgetpsiinitialization", "kbudgetpsigenericowners", "kbudgetpsidelegates", "kbudgetpsiinterfacedelegation", "kbudgetpsiinferreddelegates", "kbudgetpsisourcewrites", "kbudgetpsireceiverchains"):
                        (sources / "ZLexicalAlternative.kt").write_text(
                            "package proof.lexical\nclass LexicalAlternative(val label: String) {\n"
                            "fun rank(value: Int): Int = value + 1\n"
                            "fun rank(value: Any): Int = -1\n}\n")
                    if mode == "kbudgetpsiarithmetic":
                        declarations = {
                            "ArithModels": "class ArithBasis\nclass ArithKey\nclass ArithHolder(val basis: ArithBasis)",
                            "MutationModels": "class MutationCounter {\n"
                                              "    fun mutationRank(value: Int): Int = value\n"
                                              "    fun mutationRank(value: Any): Int = 0\n}\n"
                                              "class MutationHolder(var counter: MutationCounter, val fixed: MutationCounter)",
                            "AMutationBroad": "operator fun Any.inc(): MutationCounter = MutationCounter()",
                            "ZMutationExact": "operator fun MutationCounter.inc(): MutationCounter = this\n"
                                              "operator fun MutationCounter.dec(): MutationCounter = this",
                            "InfixModels": "class InfixBasis\nclass InfixKey\nclass InfixOther\n"
                                           "class InfixExact {\n"
                                           "    fun infixRank(value: Int): Int = value\n"
                                           "    fun infixRank(value: Any): Int = 0\n}",
                            "AInfixBroad": "class InfixBroad { fun infixRank(value: Int): Int = 0 }\n"
                                           "infix fun InfixBasis.assemble(key: Any): InfixBroad = InfixBroad()",
                            "ZInfixExact": "infix fun InfixBasis.assemble(key: InfixKey): InfixExact = InfixExact()",
                            "ArithBroad": "class ArithBroad { fun mathRank(value: Int): Int = 0 }",
                            "ArithExact": "class ArithExact {\n"
                                          "    fun mathRank(value: Int): Int = value\n"
                                          "    fun mathRank(value: Any): Int = 3\n}",
                            "AArithBroadPlus": "operator fun ArithBasis.plus(key: Any): ArithBroad = ArithBroad()",
                            "AArithBroadUnary": "operator fun Any.unaryPlus(): ArithBroad = ArithBroad()",
                            "AArithBroadRange": "operator fun ArithBasis.rangeTo(key: Any): ArithBroad = ArithBroad()",
                            "ZArithRanges": "\n".join(
                                f"operator fun ArithBasis.{name}(key: ArithKey): ArithExact = ArithExact()"
                                for name in ("rangeTo", "rangeUntil")),
                            "ZArithUnaryOperators": "\n".join(
                                f"operator fun ArithBasis.{name}(): ArithExact = ArithExact()"
                                for name in ("unaryPlus", "unaryMinus", "not")),
                            "ZArithOperators": "\n".join(
                                f"operator fun ArithBasis.{name}(key: ArithKey): ArithExact = ArithExact()"
                                for name in ("plus", "minus", "times", "div", "rem")),
                        }
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.arithmetic\n" + source + "\n")
                    if mode == "kbudgetpsielvisexit":
                        declarations = {
                            "ExitModels": "class ExitFeeder\nclass ExitKey",
                            "ExitBroad": "class ExitBroad { fun exitRank(value: Int): Int = 0 }",
                            "ExitExact": "class ExitExact {\n"
                                         "    fun exitRank(value: Int): Int = value\n"
                                         "    fun exitRank(value: Any): Int = 3\n}",
                            "AExitFactory": "fun ExitFeeder.pickExit(key: Any): ExitBroad? = ExitBroad()\n"
                                            "fun pickLocalExit(key: Any): ExitBroad? = ExitBroad()",
                            "ZExitFactory": "fun ExitFeeder.pickExit(key: ExitKey): ExitExact? = ExitExact()\n"
                                            "fun pickLocalExit(key: ExitKey): ExitExact? = ExitExact()",
                        }
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.elvisexit\n" + source + "\n")
                    if mode == "kbudgetpsielvisreceiver":
                        declarations = {
                            "ElvisReceiverTypes": "open class FallbackBase\n"
                                                  "class PreferredTarget : FallbackBase()\n"
                                                  "class FallbackSeed",
                            "AElvisBroadAim": "fun FallbackBase.aimPoint(value: Int): Int = 0",
                            "ZElvisNarrowAim": "fun PreferredTarget.aimPoint(value: Int): Int = value",
                            "AElvisBroadFallback": "fun fallbackTarget(seed: Any): FallbackBase = FallbackBase()",
                            "ZElvisNarrowFallback": "fun fallbackTarget(seed: FallbackSeed): PreferredTarget = PreferredTarget()",
                        }
                        sources = project / "scripts"
                        for index in range(780):
                            (sources / f"AElvisReceiverFiller{index:03}.kt").write_text(
                                f"package proof.elvisreceiver\nclass ElvisReceiverFiller{index:03}\n")
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.elvisreceiver\n" + source + "\n")
                    if mode == "kbudgetpsiconditionalreceiver":
                        declarations = {
                            "ConditionalReceiverTypes": "open class FallbackBase\n"
                                                  "class PreferredTarget : FallbackBase()\n"
                                                  "class FallbackSeed",
                            "AConditionalBroadAim": "fun FallbackBase.aimPoint(value: Int): Int = 0",
                            "ZConditionalNarrowAim": "fun PreferredTarget.aimPoint(value: Int): Int = value",
                            "AConditionalBroadFallback": "fun fallbackTarget(seed: Any): FallbackBase = FallbackBase()",
                            "ZConditionalNarrowFallback": "fun fallbackTarget(seed: FallbackSeed): PreferredTarget = PreferredTarget()",
                        }
                        sources = project / "scripts"
                        for index in range(780):
                            (sources / f"AConditionalReceiverFiller{index:03}.kt").write_text(
                                f"package proof.conditionalreceiver\nclass ConditionalReceiverFiller{index:03}\n")
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.conditionalreceiver\n" + source + "\n")
                    if mode in ("kbudgetpsitryreceiver", "kbudgetpsiinferredtry", "kbudgetpsiinferredtrysmall"):
                        declarations = {
                            "TryReceiverTypes": "open class FallbackBase\n"
                                                "class PreferredTarget : FallbackBase()\n"
                                                "class LoadingFailure : Exception()\n"
                                                "class CleanupSeed",
                            "ZTryRethrowFatal": "class FatalLoadingFailure : Exception()",
                            "ATryBroadAim": "fun FallbackBase.aimPoint(value: Int): Int = 0",
                            "ZTryNarrowAim": "fun PreferredTarget.aimPoint(value: Int): Int = value",
                            "ATryBroadFallback": "fun fallbackTarget(failure: Any): FallbackBase = FallbackBase()",
                            "ZTryNarrowFallback": "fun fallbackTarget(failure: LoadingFailure): PreferredTarget = PreferredTarget()",
                            "ATryBroadCleanup": "fun cleanup(seed: Any) {}",
                            "ZTryNarrowCleanup": "fun cleanup(seed: CleanupSeed) {}",
                        }
                        for index in range(0 if mode == "kbudgetpsiinferredtrysmall" else 780):
                            (sources / f"ATryReceiverFiller{index:03}.kt").write_text(
                                f"package proof.tryreceiver\nclass TryReceiverFiller{index:03}\n")
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.tryreceiver\n" + source + "\n")
                    if mode == "kbudgetpsimembership":
                        declarations = {
                            "MembershipTypes": "open class FallbackBase\n"
                                               "class PreferredTarget : FallbackBase()\n"
                                               "open class GateKey\n"
                                               "class StageKey : GateKey()\n"
                                               "class RouteWindow\n"
                                               "class RangeStart\n"
                                               "open class BroadEnd\n"
                                               "class RangeEnd : BroadEnd()",
                            "AMembershipBroadAim": "fun FallbackBase.aimPoint(value: Int): Int = 0",
                            "ZMembershipNarrowAim": "fun PreferredTarget.aimPoint(value: Int): Int = value",
                            "AMembershipBroadOperator": "operator fun RouteWindow.contains(key: GateKey): Boolean = false",
                            "ZMembershipNarrowOperator": "operator fun RouteWindow.contains(key: StageKey): Boolean = true",
                            "AMembershipBroadRange": "operator fun RangeStart.rangeTo(end: BroadEnd): RouteWindow = RouteWindow()\n"
                                                   "operator fun RangeStart.rangeUntil(end: BroadEnd): RouteWindow = RouteWindow()",
                            "ZMembershipNarrowRange": "operator fun RangeStart.rangeTo(end: RangeEnd): RouteWindow = RouteWindow()\n"
                                                    "operator fun RangeStart.rangeUntil(end: RangeEnd): RouteWindow = RouteWindow()",
                        }
                        for index in range(780):
                            (sources / f"AMembershipFiller{index:03}.kt").write_text(
                                f"package proof.membership\nclass MembershipFiller{index:03}\n")
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.membership\n" + source + "\n")
                    if mode == "kbudgetpsicomparison":
                        declarations = {
                            "ComparisonTypes": "open class FallbackBase\n"
                                               "class PreferredTarget : FallbackBase()\n"
                                               "class GameRank\n"
                                               "open class RankFloor\n"
                                               "class ExactFloor : RankFloor()\n"
                                               "class MapZone",
                            "ZComparisonBooleanAim": "fun Boolean.aimPoint(value: Int): Int = value",
                            "AComparisonBroadContains": "operator fun MapZone.contains(target: Any): Boolean = false",
                            "ZComparisonNarrowContains": "operator fun MapZone.contains(target: GameRank): Boolean = true",
                            "AComparisonBroadAim": "fun FallbackBase.aimPoint(value: Int): Int = 0",
                            "ZComparisonNarrowAim": "fun PreferredTarget.aimPoint(value: Int): Int = value",
                            "AComparisonBroadOrder": "operator fun GameRank.compareTo(target: RankFloor): Int = -1",
                            "ZComparisonNarrowOrder": "operator fun GameRank.compareTo(target: ExactFloor): Int = 1",
                        }
                        for index in range(780):
                            (sources / f"AComparisonFiller{index:03}.kt").write_text(
                                f"package proof.comparison\nclass ComparisonFiller{index:03}\n")
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.comparison\n" + source + "\n")
                    if mode == "kbudgetpsidirectcallback":
                        declarations = {
                            "DirectCallbackTypes": "open class FallbackBase\n"
                                                   "class PreferredTarget : FallbackBase()\n"
                                                   "open class CallbackInput\n"
                                                   "class PreferredInput : CallbackInput()\n"
                                                   "class Producer",
                            "ADirectCallbackBroadAim": "fun FallbackBase.aimPoint(value: Int): Int = 0",
                            "ZDirectCallbackNarrowAim": "fun PreferredTarget.aimPoint(value: Int): Int = value",
                            "ADirectCallbackBroadFactory": "fun Producer.build(input: CallbackInput, body: (CallbackInput) -> FallbackBase): FallbackBase = body(input)",
                            "ZDirectCallbackNarrowFactory": "fun Producer.build(input: PreferredInput, body: (PreferredInput) -> PreferredTarget): PreferredTarget = body(input)",
                            "ADirectCallbackBroadProject": "fun CallbackInput.project(): FallbackBase = FallbackBase()",
                            "ZDirectCallbackNarrowProject": "fun PreferredInput.project(): PreferredTarget = PreferredTarget()",
                        }
                        for index in range(780):
                            (sources / f"ADirectCallbackFiller{index:03}.kt").write_text(
                                f"package proof.directcallback\nclass DirectCallbackFiller{index:03}\n")
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.directcallback\n" + source + "\n")
                    if mode == "kbudgetpsidelegatemenu":
                        declarations = {
                            "DelegateMenuLeaf": "class MenuLeaf {\n"
                                                "    val menuItemCaption = \"caption\"\n"
                                                "    fun menuItemRender(value: Int) = value\n"
                                                "    private val menuItemSecret = \"private\"\n"
                                                "}\n"
                                                "class FallbackLeaf { val menuItemWrong = \"not the delegate result\" }",
                            "AMenuSlot": "open class MenuSlot\nclass ExactSlot : MenuSlot()\n"
                                         "fun acquire(value: Int): ExactSlot = ExactSlot()",
                            "AMenuFallbackRead": "import kotlin.reflect.KProperty\n"
                                                 "operator fun MenuSlot.getValue(owner: Any?, property: KProperty<*>): FallbackLeaf = FallbackLeaf()",
                            "ZMenuExactRead": "import kotlin.reflect.KProperty\n"
                                              "operator fun ExactSlot.getValue(owner: Any?, property: KProperty<*>): MenuLeaf = MenuLeaf()",
                            "ZMenuVisibleExtension": "fun MenuLeaf.menuItemExtension() = menuItemCaption",
                            "AMenuFallbackFactory": "fun pickMenu(value: Any): FallbackLeaf = FallbackLeaf()",
                            "ZMenuExactFactory": "fun pickMenu(value: Int): MenuLeaf = MenuLeaf()",
                            "MenuHolder": "class Holder { val current by acquire(3) }",
                        }
                        for index in range(780):
                            (sources / f"AMenuFiller{index:03}.kt").write_text(
                                f"package proof.delegatemenu\nclass MenuFiller{index:03}\n")
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.delegatemenu\n" + source + "\n")
                    if mode == "kbudgetoverlayisolation":
                        declarations = {
                            "OverlayIsolationTypes": "open class OverlayIsolationBase\nclass OverlayIsolationSeed : OverlayIsolationBase()",
                            "OverlayIsolationExact": "class OverlayIsolationExact {\n"
                                                     "    fun overlayRank(value: Int): Int = value\n"
                                                     "    fun overlayRank(value: Any): Int = 3\n}",
                            "OverlayIsolationNew": "class OverlayIsolationNew { fun overlayRank(value: Int): Int = 9 }",
                            "AOverlayIsolationFactory": "fun pickIsolation(seed: OverlayIsolationBase): OverlayIsolationExact = OverlayIsolationExact()",
                        }
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.overlayisolation\n" + source + "\n")
                    if mode == "kbudgetpsicallbackresult":
                        declarations = {
                            "PipeModels": "class PipeCarrier\nclass PipeSeed\nclass PipePayload(val rank: Int)",
                            "PipeBroad": "class PipeBroad(val selected: Int) { fun pipelineRank(value: Int): Int = 0 }",
                            "PipeExact": "class PipeExact(val selected: Int = 0) {\n"
                                         "    fun pipelineRank(value: Int): Int = value\n"
                                         "    fun pipelineRank(value: Any): Int = 3\n}",
                            "APipeBroadProducer": "fun PipeCarrier.selectResult(seed: Any, transform: (PipePayload) -> Int): PipeBroad = PipeBroad(transform(PipePayload(0)))",
                            "ZPipeProducer": "fun PipeCarrier.selectResult(seed: PipeSeed, transform: (PipePayload) -> Int): PipeExact = PipeExact(transform(PipePayload(1)))",
                        }
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.callbackresult\n" + source + "\n")
                    if mode == "kbudgetpsiboundresult":
                        declarations = {
                            "RefModels": "class RefRelay\nclass RefKey\nclass RefHolder(val relay: RefRelay)",
                            "RefBroad": "class RefBroad { fun rankAfterReference(value: Int): Int = 0 }",
                            "RefExact": "class RefExact {\n"
                                        "    fun rankAfterReference(value: Int): Int = value\n"
                                        "    fun rankAfterReference(value: Any): Int = 3\n}",
                            "ARefProducer": "fun Any.produceResult(key: RefKey): RefBroad = RefBroad()",
                            "ZRefProducer": "fun RefRelay.produceResult(key: RefKey): RefExact = RefExact()",
                        }
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.boundresult\n" + source + "\n")
                    if mode == "kbudgetpsinotnull":
                        for index in range(769):
                            (sources / f"AssertReceiverDecoy{index:03}.kt").write_text(
                                f"package proof.notnullreceiver\nfun unusedAssertReceiver{index:03}() = {index}\n")
                        declarations = {
                            "NullableModels": "class NullableHolder(val value: CertainTarget?)\nclass KnownKey",
                            "CertainTarget": "class CertainTarget {\n"
                                             "    fun rankAfterAssertion(value: Int): Int = value\n"
                                             "    fun rankAfterAssertion(value: Any): Int = 3\n}",
                            "BroadNullableTarget": "class BroadNullableTarget { fun rankAfterAssertion(value: Int): Int = 0 }",
                            "ANullableProducer": "fun NullableHolder.pickNullable(key: Any): BroadNullableTarget? = null",
                            "ZNullableProducer": "fun NullableHolder.pickNullable(key: KnownKey): CertainTarget? = value",
                        }
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.notnullreceiver\n" + source + "\n")
                    if mode == "kbudgetpsicasts":
                        declarations = {
                            "CastModels": "open class CastBroad\nclass CastExact : CastBroad()\n"
                                          "class CastHolder(val item: Any)",
                            "ACastExtension": "fun CastBroad.castRank(value: Int): Int = 0",
                            "ZCastExtension": "fun CastExact.castRank(value: Int): Int = value\n"
                                              "fun CastExact.castRank(value: Any): Int = 3",
                        }
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.castscope\n" + source + "\n")
                    if mode == "kbudgetpsiindexedread":
                        declarations = {
                            "IndexExact": "class IndexExact {\n"
                                          "    fun inspectIndex(value: Int): Int = value\n"
                                          "    fun inspectIndex(value: Any): Int = 0\n}",
                            "IndexBroad": "class IndexBroad { fun inspectIndex(value: Int): Int = 3 }",
                            "IndexBox": "class IndexBox",
                            "IndexKey": "class IndexKey",
                            "IndexHolder": "class IndexHolder(val box: IndexBox)",
                            "AIndexOperator": "operator fun IndexBox.get(key: Any): IndexBroad = IndexBroad()",
                            "ZIndexOperator": "operator fun IndexBox.get(key: IndexKey): IndexExact = IndexExact()\n"
                                              "operator fun IndexBox.get(key: IndexKey, layer: Int): IndexExact = IndexExact()",
                        }
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.indexedread\n" + source + "\n")
                    if mode == "kbudgetpsiindexedupdate":
                        declarations = {
                            "IndexUpdateExact": "class IndexUpdateExact {\n"
                                                "    fun inspectUpdate(value: Int): Int = value\n"
                                                "    fun inspectUpdate(value: Any): Int = 0\n}",
                            "IndexUpdateModels": "class IndexUpdateBox\nclass IndexUpdateReadOnly\n"
                                                 "class IndexUpdateKey",
                            "IndexUpdateReads": "operator fun IndexUpdateBox.get(key: IndexUpdateKey): IndexUpdateExact = IndexUpdateExact()\n"
                                                "operator fun IndexUpdateReadOnly.get(key: IndexUpdateKey): IndexUpdateExact = IndexUpdateExact()\n"
                                                "operator fun IndexUpdateExact.inc(): IndexUpdateExact = this\n"
                                                "operator fun IndexUpdateExact.dec(): IndexUpdateExact = this",
                            "AIndexUpdateWrite": "operator fun IndexUpdateBox.set(key: Any, value: IndexUpdateExact) {}",
                            "ZIndexUpdateWrite": "operator fun IndexUpdateBox.set(key: IndexUpdateKey, value: IndexUpdateExact) {}",
                        }
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.indexedupdate\n" + source + "\n")
                    if mode == "kbudgetpsicatchscope":
                        declarations = {
                            "CatchModels": "open class ScopeBroad : Exception()\n"
                                           "class ScopeNarrow : ScopeBroad()",
                            "ACatchBroad": "fun ScopeBroad.scopeRank(value: Int): Int = 0",
                            "ZCatchNarrow": "fun ScopeNarrow.scopeRank(value: Int): Int = value",
                            "CatchThrower": "fun maybeThrow(error: ScopeBroad) { if (error.message != null) throw error }",
                            "InvalidCatch": "class NotThrowable { fun scopeRank(value: Int): Int = 7 }",
                        }
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.catchscope\n" + source + "\n")
                    if mode == "kbudgetpsibranchlocal":
                        declarations = {
                            "BranchBroad": "open class BranchBroad { open fun branchRank(value: Int): Int = 0 }",
                            "BranchExact": "class BranchExact : BranchBroad() {\n"
                                           "    override fun branchRank(value: Int): Int = value\n"
                                           "    fun branchRank(value: Any): Int = 3\n}",
                            "BranchSeed": "class BranchSeed",
                            "ABranchFactory": "fun branchFactory(seed: Any) = BranchBroad()",
                            "ZBranchFactory": "fun branchFactory(seed: BranchSeed) = BranchExact()",
                        }
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.branchlocal\n" + source + "\n")
                    if mode == "kbudgetpsiquallocal":
                        declarations = {
                            "QualExact": "class QualExact {\n"
                                         "    fun inspectRank(value: Int): Int = value\n"
                                         "    fun inspectRank(value: Any): Int = 0\n}",
                            "QualBroad": "class QualBroad { fun inspectRank(value: Int): Int = 3 }",
                            "QualSeed": "class QualSeed",
                            "QualCatalog": "class QualCatalog(val preferred: QualExact = QualExact())",
                            "QualProviders": "object QualProviders { val catalog = QualCatalog() }",
                            "AQualFactory": "fun QualCatalog.chooseQualified(seed: Any, count: Int) = QualBroad()",
                            "ZQualFactory": "fun QualCatalog.chooseQualified(seed: QualSeed, count: Int) = QualExact()",
                        }
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.quallocal\n" + source + "\n")
                    if mode == "kbudgetpsiinferredlocals":
                        declarations = {
                            "LocalExact": "class LocalExact {\n"
                                          "    fun localRank(value: Int): Int = value\n"
                                          "    fun localRank(value: Any): Int = 0\n}",
                            "LocalBroad": "class LocalBroad { fun localRank(value: Int): Int = 3 }",
                            "LocalSeed": "class LocalSeed",
                            "ALocalBroadFactory": "fun chooseLocal(seed: Any, count: Int) = LocalBroad()",
                            "ZLocalExactFactory": "fun chooseLocal(seed: LocalSeed, count: Int) = LocalExact()",
                        }
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.inferredlocal\n" + source + "\n")
                    if mode == "kbudgetpsidestructuredscope":
                        declarations = {
                            "ExactChoice": "class ExactChoice {\n"
                                           "    fun rank(value: Int): Int = value\n"
                                           "    fun rank(value: Any): Int = 0\n}",
                            "BroadChoice": "class BroadChoice { fun rank(value: Int): Int = 3 }",
                            "ChoiceSeed": "class ChoiceSeed",
                            "ChoiceRow": "data class ChoiceRow(val label: String, val choice: ExactChoice)",
                            "AChoiceComponent": "operator fun Any.component1(): BroadChoice = BroadChoice()",
                            "YChoiceLabel": "operator fun ChoiceSeed.component2(): String = \"unused\"",
                            "ZChoiceComponent": "operator fun ChoiceSeed.component1(): ExactChoice = ExactChoice()",
                        }
                        for name, source in declarations.items():
                            (sources / (name + ".kt")).write_text("package proof.destructuring\n" + source + "\n")
                    if mode == "kbudgetpsiwhenscope":
                        (sources / "BranchOverloadAmbiguity.kt").write_text(
                            "package proof.lexical\n"
                            "fun LexicalItem.ambiguousBranch(value: Comparable<*>): Int = 1\n"
                            "fun LexicalItem.ambiguousBranch(value: Number): Int = 2\n")
                    if mode == "kbudgetpsiloopscope":
                        (sources / "LoopIteratorTypes.kt").write_text("""package proof.lexical
class LoopRange
interface LeftLoop
interface RightLoop
class AmbiguousLoop : LeftLoop, RightLoop
class ExactIterator {
    operator fun hasNext(): Boolean = false
    operator fun next(): LexicalItem = LexicalItem("exact")
}
class BroadIterator {
    operator fun hasNext(): Boolean = false
    operator fun next(): LexicalAlternative = LexicalAlternative("broad")
}
""")
                        (sources / "ZLoopExactIterator.kt").write_text(
                            "package proof.lexical\noperator fun LoopRange.iterator(): ExactIterator = ExactIterator()\n")
                        (sources / "ALoopFallbackIterator.kt").write_text(
                            "package proof.lexical\noperator fun Any.iterator(): BroadIterator = BroadIterator()\n")
                        (sources / "AmbiguousLoopIterators.kt").write_text("""package proof.lexical
operator fun LeftLoop.iterator(): ExactIterator = ExactIterator()
operator fun RightLoop.iterator(): BroadIterator = BroadIterator()
""")
                    if mode == "kbudgetpsigenericscope":
                        (sources / "ZGenericShapes.kt").write_text("""package proof.generics
class GenericBox<T>(val value: T)
class Consumer<T> {
    fun accept(value: T): Int = 1
}
class Outer<T> {
    inner class Inner<U> {
        fun tag(value: Int): Int = value
        fun tag(value: Any): Int = 0
    }
}
private class HiddenPayload
""")
                        (sources / "ZGenericExact.kt").write_text(
                            "package proof.generics\nfun <T> GenericBox<T>.select(value: Int): Int = value\n")
                        (sources / "AGenericBroad.kt").write_text(
                            "package proof.generics\nfun <T> GenericBox<T>.select(value: Any): Int = 0\n")
                        (sources / "ALeftPayload.kt").write_text("package proof.generics.left\nclass Payload\n")
                        (sources / "ZRightPayload.kt").write_text("package proof.generics.right\nclass Payload\n")
                    if mode == "kbudgetpsifunctiontypes":
                        (sources / "ZCallbackTypes.kt").write_text("""package proof.callbacks
class CallbackInput
class CallbackOutput
interface LeftMarker
interface RightMarker
class BothMarkers : LeftMarker, RightMarker
typealias DeferredCallback = CallbackInput.(Int) -> CallbackOutput
""")
                        (sources / "ZHigherOrderExact.kt").write_text(
                            "package proof.callbacks\nfun choose(step: CallbackInput.(Int) -> CallbackOutput): Int = 1\n")
                        (sources / "AHigherOrderBroad.kt").write_text("package proof.callbacks\nfun choose(step: Any): Int = 0\n")
                        (sources / "HigherOrderAmbiguity.kt").write_text("""package proof.callbacks
fun ambiguousCallback(step: (CallbackInput) -> CallbackOutput, flag: LeftMarker): Int = 1
fun ambiguousCallback(step: (CallbackInput) -> CallbackOutput, flag: RightMarker): Int = 2
""")
                    if mode == "kbudgetpsieffects":
                        (sources / "ScopedServices.kt").write_text("""package proof.scoped
open class ScopedService {
    fun rank(value: Int): Int = value
    fun rank(value: Any): Int = 0
    suspend fun suspendRank(value: Int): Int = value
    suspend fun suspendRank(value: Any): Int = 0
}
class ScopedLeft : ScopedService()
class ScopedRight : ScopedService()
class ScopedOutput
""")
                        (sources / "ZContextExact.kt").write_text(
                            "package proof.scoped\ncontext(service: ScopedService)\nfun chooseContext(value: Int): Int = value\n")
                        (sources / "AContextBroad.kt").write_text(
                            "package proof.scoped\ncontext(service: ScopedService)\nfun chooseContext(value: Any): Int = 0\n")
                        (sources / "ZDeferredExact.kt").write_text(
                            "package proof.scoped\ncontext(service: ScopedService)\nsuspend fun chooseDeferred(value: Int): Int = value\n")
                        (sources / "ADeferredBroad.kt").write_text(
                            "package proof.scoped\ncontext(service: ScopedService)\nsuspend fun chooseDeferred(value: Any): Int = 0\n")
                    if mode == "kbudgetpsicontexttypes":
                        (sources / "ZContextFunctionTypes.kt").write_text("""package proof.contextual
open class ContextEnv
class ContextLeft : ContextEnv()
class ContextRight : ContextEnv()
class ContextTarget
class ContextResult
typealias ContextCall = context(ContextEnv) (Int) -> ContextResult
""")
                        (sources / "ZContextualExact.kt").write_text(
                            "package proof.contextual\nfun chooseContextual(step: context(ContextEnv) (Int) -> ContextResult): Int = 1\n")
                        (sources / "AContextualBroad.kt").write_text(
                            "package proof.contextual\nfun chooseContextual(step: Any): Int = 0\n")
                        (sources / "ZPlainExtensionExact.kt").write_text(
                            "package proof.contextual\nfun ContextTarget.plainAim(input: Int): Int = input\n")
                        (sources / "APlainExtensionBroad.kt").write_text(
                            "package proof.contextual\nfun ContextTarget.plainAim(input: Any): Int = 0\n")
                        (sources / "ZContextExtensionExact.kt").write_text(
                            "package proof.contextual\ncontext(_: ContextEnv)\n"
                            "fun ContextTarget.aimPoint(input: Int): Int = input\n")
                        (sources / "AContextExtensionBroad.kt").write_text(
                            "package proof.contextual\ncontext(_: ContextEnv)\n"
                            "fun ContextTarget.aimPoint(input: Any): Int = 0\n")
                    if mode in ("kbudgetpsiinheritance", "kbudgetpsiparentarguments"):
                        (sources / "RootModel.kt").write_text("""package proof.inherited
open class RootModel<T> {
    open val selected: Int = 5
    open fun select(value: T): Int = 1
    open fun select(value: Any): Int = 0
}
""")
                        (sources / "MiddleModel.kt").write_text("package proof.inherited\nopen class MiddleModel<T> : RootModel<T>()\n")
                        (sources / "OtherModel.kt").write_text("package proof.inherited\nclass OtherModel { fun select(value: Int): Int = 9 }\n")
                        (sources / "LeftBranch.kt").write_text("package proof.inherited\ninterface LeftBranch { fun pick(value: Int): Int = 1 }\n")
                        (sources / "RightBranch.kt").write_text("package proof.inherited\ninterface RightBranch { fun pick(value: Int): Int = 2 }\n")
                        (sources / "AmbiguousBranches.kt").write_text("""package proof.inherited
interface NumberBranch { fun choose(value: Number): Int = 1 }
interface ComparableBranch { fun choose(value: Comparable<*>): Int = 2 }
""")
                        (sources / "ZInheritedExact.kt").write_text("package proof.inherited\nfun RootModel<Int>.decorate(value: Int): Int = 1\n")
                        (sources / "AInheritedBroad.kt").write_text("package proof.inherited\nfun Any.decorate(value: Int): Int = 0\n")
                    if mode == "kbudgetpsiparentarguments":
                        (sources / "ArgumentBridge.kt").write_text('''package proof.inherited
class ConstructorSeed
open class ArgumentBridge<T>(seed: String, count: Int) : RootModel<T>()
''')
                        (sources / "AConstructorSeedBroad.kt").write_text(
                            "package proof.inherited\nfun prepareSeed(input: Any): String = \"broad\"\n")
                        (sources / "ZConstructorSeedExact.kt").write_text('''package proof.inherited
fun prepareSeed(input: ConstructorSeed): String = "exact"
private fun hiddenSeed(input: ConstructorSeed): String = "hidden"
''')
                    if mode == "kbudgetpsiinitialization":
                        (sources / "InitTypes.kt").write_text("""package proof.initflow
class Payload
class Alternate {
    fun initialize(value: Int): Int = value
}
open class Parent<T>(starting: Int) {
    fun initialize(value: T): Int = 1
    fun initialize(value: Any): Int = 0
}
""")
                        (sources / "AInitializerBroad.kt").write_text(
                            "package proof.initflow\nfun evaluate(value: Any): Int = 0\n")
                        (sources / "ZInitializerExact.kt").write_text(
                            "package proof.initflow\nfun evaluate(value: Payload): Int = 1\n")
                    if mode == "kbudgetpsigenericowners":
                        (sources / "GenericLimits.kt").write_text("""package proof.owner
open class Limit {
    fun fromBound(value: Int): Int = value
}
interface Marker {
    fun fromMarker(value: Int): Int = value
}
class Choice
""")
                        (sources / "GenericParent.kt").write_text("""package proof.owner
open class Parent<T>(starting: Int) {
    fun select(value: T): Int = 1
    fun select(value: Any): Int = 0
}
""")
                        (sources / "GenericBridge.kt").write_text(
                            "package proof.owner\nopen class Bridge<T>(initial: Int) : Parent<T>(initial)\n")
                        (sources / "AGenericBroad.kt").write_text(
                            "package proof.owner\nfun evaluate(value: Any): Int = 0\n")
                        (sources / "ZGenericExact.kt").write_text(
                            "package proof.owner\nfun evaluate(value: Limit): Int = 1\n")
                        (sources / "PrivateGeneric.kt").write_text(
                            "package proof.owner\nprivate fun Limit.unavailable(value: Int): Int = value\n")
                    if mode == "kbudgetpsidelegates":
                        (sources / "DelegateTypes.kt").write_text("""package proof.delegate
class RawSlot(val initial: Int)
class InstalledSlot(var stored: Int)
open class DelegateOwner {
    fun createSlot(value: Int): RawSlot = RawSlot(value)
    fun createSlot(value: Any): RawSlot = RawSlot(0)
}
""")
                        (sources / "ASlotBroad.kt").write_text(
                            "package proof.delegate\nfun makeSlot(value: Any): RawSlot = RawSlot(0)\n")
                        (sources / "ZSlotFactory.kt").write_text(
                            "package proof.delegate\nfun makeSlot(value: Int): RawSlot = RawSlot(value)\n")
                        (sources / "BroadDelegateOperators.kt").write_text("""package proof.delegate
import kotlin.reflect.KProperty
operator fun Any.getValue(ref: Any?, property: KProperty<*>): Int = 0
operator fun Any.setValue(ref: Any?, property: KProperty<*>, value: Int) = Unit
""")
                        (sources / "ZInstallSlot.kt").write_text("""package proof.delegate
import kotlin.reflect.KProperty
operator fun RawSlot.provideDelegate(ref: Any?, property: KProperty<*>): InstalledSlot = InstalledSlot(initial)
""")
                        (sources / "ZReadSlot.kt").write_text("""package proof.delegate
import kotlin.reflect.KProperty
operator fun InstalledSlot.getValue(ref: Any?, property: KProperty<*>): Int = stored
""")
                        (sources / "ZWriteSlot.kt").write_text("""package proof.delegate
import kotlin.reflect.KProperty
operator fun InstalledSlot.setValue(ref: Any?, property: KProperty<*>, value: Int) {
    stored = value
}
""")
                        (sources / "ExternalDelegatedValue.kt").write_text("""package proof.externaldelegate
import proof.delegate.*
val sharedAmount: Int by makeSlot(7)
""")
                    if mode == "kbudgetpsiinterfacedelegation":
                        (sources / "StreamPort.kt").write_text("""package proof.forwarded
interface StreamPort<T> {
    val width: Int
    fun choose(value: T): Int
    fun choose(value: Any): Int
    fun inspectDefault(value: Int): Int = value
}
""")
                        (sources / "OtherPorts.kt").write_text("""package proof.forwarded
interface AuditPort { fun audit(value: Int): Int }
interface NumberPort { fun clash(value: Number): Int }
interface ComparablePort { fun clash(value: Comparable<*>): Int }
""")
                        (sources / "Worker.kt").write_text("""package proof.forwarded
class Worker : StreamPort<Int> {
    override val width: Int = 5
    override fun choose(value: Int): Int = value
    override fun choose(value: Any): Int = 0
}
""")
                        (sources / "AForwardBroad.kt").write_text(
                            "package proof.forwarded\nfun attach(value: Any): StreamPort<Int> = Worker()\n")
                        (sources / "ZForwardExact.kt").write_text(
                            "package proof.forwarded\nfun attach(value: Worker): StreamPort<Int> = value\n")
                        (sources / "AForwardDecoration.kt").write_text(
                            "package proof.forwarded\nfun Any.decorate(value: Int): Int = 0\n")
                        (sources / "ZForwardDecoration.kt").write_text(
                            "package proof.forwarded\nfun StreamPort<Int>.decorate(value: Int): Int = value\n")
                    if mode == "kbudgetpsiinferreddelegates":
                        (sources / "InferredWidget.kt").write_text("""package proof.inferreddelegate
class Widget { val caption: String = "widget" }
open class SlotBase(var item: Widget)
class WidgetSlot(item: Widget) : SlotBase(item)
""")
                        (sources / "InferredAlternate.kt").write_text("""package proof.inferreddelegate
class Alternate { val caption: String = "alternate" }
""")
                        (sources / "AInferredBroad.kt").write_text(
                            "package proof.inferreddelegate\nfun acquire(value: Any): WidgetSlot = WidgetSlot(Widget())\n"
                            "fun locate(value: Any): Alternate = Alternate()\n")
                        (sources / "ZInferredExact.kt").write_text(
                            "package proof.inferreddelegate\nfun acquire(value: Int): WidgetSlot = WidgetSlot(Widget())\n")
                        (sources / "ZInferredLocate.kt").write_text(
                            "package proof.inferreddelegate\nfun locate(value: Int): Widget = Widget()\n")
                        (sources / "InferredDelegateOperators.kt").write_text("""package proof.inferreddelegate
import kotlin.reflect.KProperty
operator fun SlotBase.getValue(owner: Any?, property: KProperty<*>): Widget = Widget()
operator fun SlotBase.setValue(owner: Any?, property: KProperty<*>, value: Widget) { item = value }
""")
                        (sources / "ZInferredRead.kt").write_text("""package proof.inferreddelegate
import kotlin.reflect.KProperty
operator fun WidgetSlot.getValue(owner: Any?, property: KProperty<*>): Widget = item
""")
                        (sources / "ShadowLazy.kt").write_text("""package proof.lazyscope
import proof.inferreddelegate.Widget
class ShadowReceiver {
    fun locate(value: Int): Widget = Widget()
}
fun lazy(initializer: ShadowReceiver.() -> Widget): Lazy<Widget> = kotlin.lazy { ShadowReceiver().initializer() }
""")
                    if mode == "kbudgetpsisourcewrites":
                        (sources / "WriteSlotBase.kt").write_text("""package proof.sourcewrite
import kotlin.reflect.KProperty
open class BaseSlot(var stored: Int)
class SpecificSlot(initial: Int) : BaseSlot(initial)
operator fun BaseSlot.getValue(owner: Any?, property: KProperty<*>): Int = stored
operator fun BaseSlot.setValue(owner: Any?, property: KProperty<*>, value: Int) {
    stored = value
}
""")
                        (sources / "ZSpecificSetter.kt").write_text("""package proof.sourcewrite
import kotlin.reflect.KProperty
operator fun SpecificSlot.setValue(owner: Any?, property: KProperty<*>, value: Int) {
    stored = value
}
""")
                        (sources / "DifferentStorage.kt").write_text("""package proof.sourcewrite
import kotlin.reflect.KProperty
class LocalSlot(var current: Int) {
    operator fun getValue(owner: Any?, property: KProperty<*>): Int = current
    operator fun setValue(owner: Any?, property: KProperty<*>, value: Int) { current = value }
}
""")
                        (sources / "AuthoredSetter.kt").write_text("""package proof.sourcewrite
class SetterOwner {
    var amount: Int = 0
        set(value) { field = value }
    var restricted: Int = 0
        private set
}
""")
                        (sources / "ExternalWriteOwner.kt").write_text("""package proof.externalwrite
import proof.sourcewrite.*
class ExternalWriteOwner {
    var individual by SpecificSlot(2)
}
""")
                        (sources / "InPlaceWrite.kt").write_text("""package proof.sourcewrite
import kotlin.reflect.KProperty
class Accumulator {
    operator fun plusAssign(value: Int) {}
}
class AccumulatedSlot {
    private val item = Accumulator()
    operator fun getValue(owner: Any?, property: KProperty<*>): Accumulator = item
}
""")
                    if mode == "kbudgetpsireceivercompletion":
                        for name, content in {
                            "MenuLeaf": """package proof.menuleaf
class MenuLeaf {
    val menuItemCaption = "leaf"
    fun menuItemRender(value: Int) = value
    private val menuItemSecret = "hidden"
}
class MenuFallback { val menuItemWrong = "fallback" }
""",
                            "MenuFrames": """package proof.menuframe
class MenuCell<T>(val item: T)
class MenuSurface<T>(val cell: MenuCell<T>)
""",
                            "MenuState": """package proof.menuowner
import proof.menuframe.*
class MenuState<T>(private val initial: T) {
    val retained by lazy { MenuSurface(MenuCell(initial)) }
    private val secret by lazy { MenuSurface(MenuCell(initial)) }
    fun surface(): proof.menuframe.MenuSurface<T> = retained
}
""",
                            "MenuComputed": """package proof.menuowner
import proof.menuoperator.*
class MenuComputed { val projection by lazy { MenuKey() + 1 } }
""",
                            "AMenuBroadOperator": """package proof.menuoperator
import proof.menuframe.*
import proof.menuleaf.MenuFallback
class MenuKey
operator fun Any.plus(value: Int): MenuSurface<MenuFallback> = MenuSurface(MenuCell(MenuFallback()))
""",
                            "ZMenuNarrowOperator": """package proof.menuoperator
import proof.menuframe.*
import proof.menuleaf.MenuLeaf
operator fun MenuKey.plus(value: Int): MenuSurface<MenuLeaf> = MenuSurface(MenuCell(MenuLeaf()))
""",
                            "ZMenuVisibleExtension": """package proof.menuextension
import proof.menuleaf.MenuLeaf
fun MenuLeaf.menuItemExtension() = menuItemCaption
""",
                            "MenuAliasedExtension": """package proof.menuextension
import proof.menuleaf.MenuLeaf
fun MenuLeaf.renamedMenu() = menuItemCaption
private fun MenuLeaf.menuItemHidden() = menuItemCaption
""",
                            "MenuUnreachable": """package proof.arguments
fun unreachableMenu() = missingMenuValue()
""",
                        }.items():
                            (sources / f"{name}.kt").write_text(content)
                    if mode == "kbudgetpsireceiverchains":
                        (sources / "ForwardExactLeaf.kt").write_text("""package proof.chainleaf
class ExactLeaf {
    val caption: String = "specific"
    fun render(value: Int): String = value.toString()
    fun render(value: Any): String = "broad"
}
""")
                        (sources / "ForwardFallbackLeaf.kt").write_text("""package proof.chainleaf
class FallbackLeaf {
    val caption: String = "fallback"
    fun render(value: Int): String = "fallback-int"
    fun render(value: Any): String = "fallback-any"
}
""")
                        (sources / "ForwardFrames.kt").write_text("""package proof.chainframe
class Cell<T>(val item: T)
class Surface<T>(val cell: Cell<T>)
""")
                        (sources / "ForwardGenericOwner.kt").write_text("""package proof.chainowner
import proof.chainframe.*
class RemoteState<T>(private val initial: T) {
    val retained by lazy { Surface(Cell(initial)) }
    private val secret by lazy { Surface(Cell(initial)) }
    fun surface(): proof.chainframe.Surface<T> = retained
    fun surfaceWith(vararg slots: Int): proof.chainframe.Surface<T> = retained
}
""")
                        (sources / "ForwardPublicValue.kt").write_text("""package proof.chainfacade
import proof.chainframe.*
import proof.chainleaf.ExactLeaf
val sharedProjection by lazy { Surface(Cell(ExactLeaf())) }
fun buildSurface(priority: Int): Surface<ExactLeaf> = Surface(Cell(ExactLeaf()))
""")
                        for name, subtype, argument in (("APackageFactory", "FallbackLeaf", "Any"),
                                                         ("ZPackageFactory", "ExactLeaf", "Int")):
                            (sources / f"{name}.kt").write_text(f"""package test.project
import proof.chainframe.*
import proof.chainleaf.{subtype}
fun buildPackageSurface(priority: {argument}): Surface<{subtype}> = Surface(Cell({subtype}()))
""")
                        for name, subtype, argument in (("AQualifiedFactory", "FallbackLeaf", "Any"),
                                                         ("ZQualifiedFactory", "ExactLeaf", "Int")):
                            (sources / f"{name}.kt").write_text(f"""package proof.chainqualified
import proof.chainframe.*
import proof.chainleaf.{subtype}
fun buildQualifiedSurface(priority: {argument}): Surface<{subtype}> = Surface(Cell({subtype}()))
""")
                        (sources / "ZQualifiedShadow.kt").write_text("""package test.project
import proof.chainframe.*
import proof.chainleaf.FallbackLeaf
class QualifiedFactoryFacade {
    val chainqualified: QualifiedFactoryFacade get() = this
    fun buildQualifiedSurface(priority: Int): Surface<FallbackLeaf> = Surface(Cell(FallbackLeaf()))
}
val proofShadow: QualifiedFactoryFacade = QualifiedFactoryFacade()
""")
                        (sources / "ZOperatorExact.kt").write_text("""package proof.chainoperator
import proof.chainframe.*
import proof.chainleaf.ExactLeaf
operator fun GaugeKey.plus(value: Int): Surface<ExactLeaf> = Surface(Cell(ExactLeaf()))
""")
                        (sources / "AOperatorBroad.kt").write_text("""package proof.chainoperator
import proof.chainframe.*
import proof.chainleaf.FallbackLeaf
class GaugeKey
operator fun Any.plus(value: Int): Surface<FallbackLeaf> = Surface(Cell(FallbackLeaf()))
""")
                        (sources / "ForwardComputedOwner.kt").write_text("""package proof.chainowner
import proof.chainoperator.*
class ComputedState {
    val projection by lazy { GaugeKey() + 1 }
}
""")
                        (sources / "ZNarrowChain.kt").write_text("""package proof.chainextension
import proof.chainframe.Surface
import proof.chainleaf.ExactLeaf
fun Surface<ExactLeaf>.specialize(value: Int): Surface<ExactLeaf> = this
""")
                        (sources / "ABroadChain.kt").write_text("""package proof.chainextension
import proof.chainframe.*
import proof.chainleaf.FallbackLeaf
fun Any.specialize(value: Int): Surface<FallbackLeaf> = Surface(Cell(FallbackLeaf()))
""")
                    for name, declaration in fixtures.items():
                        (sources / f"{name}.kt").write_text(f"package proof.arguments\n{declaration}\n")
                elif mode in budget_references:
                    sources = project / "scripts"
                    multiline_chain = mode == "kbudgetmultilinealiaschain"
                    renamed_collection_chain = mode == "kbudgetrenamedcollectionchain"
                    imported_collection_chain = renamed_collection_chain or mode == "kbudgetimportedcollectionchain"
                    default_collection_chain = imported_collection_chain or mode == "kbudgetdefaultcollectionchain"
                    combined_rename_chain = mode == "kbudgetcombinedrenamedchain"
                    renamed_function_chain = combined_rename_chain or mode == "kbudgetrenamedfunctionchain"
                    qualified_chain = (multiline_chain or default_collection_chain or renamed_function_chain
                                       or mode == "kbudgetqualifiedaliaschain")
                    qualified_alias = mode in ("kbudgetqualifiedaliasreference", "kbudgetrenamedexpectedalias")
                    graph_hops = qualified_chain or qualified_alias or mode == "kbudgetgraphhopsreference"
                    nested_hops = graph_hops or mode == "kbudgetnestedhopsreference"
                    mapped_hops = nested_hops or mode == "kbudgetmappedhopsreference"
                    custom_hops = mapped_hops or mode == "kbudgetcustomhopsreference"
                    wrapped_hops = custom_hops or mode == "kbudgetwrappedhopsreference"
                    # This workflow requires a clean compile. The default fixture omits ChainBase.
                    (sources / "chain_middle.kt").unlink()
                    if mode == "kbudgetrootfunctionchain":
                        (sources / "RootExpected.kt").write_text("typealias RootExpected<T> = RootHop<T>\n")
                        (sources / "RootPrivate.kt").write_text("private typealias RootPrivate<T> = RootHop<T>\n")
                        (sources / "RootOmitted.kt").write_text("typealias RootOmitted<T> = RootLate<T>\n")
                        (sources / "RootHop.kt").write_text(
                            "typealias RootHop<T> = RootFunction<T>\n")
                        (sources / "RootFunction.kt").write_text("typealias RootFunction<T> = (T) -> Int\n")
                        (sources / "ZZOmittedRoot.kt").write_text(
                            "// " + "x" * 16_384 + "\ntypealias RootLate<T> = (T) -> Int\n")
                    if qualified_chain:
                        (sources / "QualifiedChain.kt").write_text(
                            "package proof.reference\n"
                            "typealias QualifiedChain<T> = proof.forward.QualifiedHop<T>\n"
                            "private typealias QualifiedPrivate<T> = proof.forward.QualifiedHop<T>\n")
                        (sources / "ZZLateQualifiedAlias.kt").write_text(
                            "package proof.reference\ntypealias QualifiedLate<T> = proof.forward.LateHop<T>\n")
                        (sources / "QualifiedHop.kt").write_text(
                            "package proof.forward\n"
                            "typealias QualifiedHop<T> = proof.target.StringRoot<proof.wrapper.ProjectList<T>, kotlin.Int>\n")
                        (sources / "ZZOmittedQualifiedHop.kt").write_text(
                            "package proof.forward\n// " + "x" * 16_384
                            + "\ntypealias LateHop<T> = proof.target.StringRoot<proof.wrapper.ProjectList<T>, kotlin.Int>\n")
                        (sources / "QualifiedRoots.kt").write_text(
                            "package proof.target\ntypealias StringRoot<T, R> = (T) -> R\n")
                        (sources / "ProjectList.kt").write_text(
                            "package proof.wrapper\n"
                            "typealias ProjectList<T> = proof.inner.InnerMap<proof.items.ProjectItems<T>, kotlin.Int>\n")
                        (sources / "ProjectItems.kt").write_text(
                            "package proof.items\ntypealias ProjectItems<T> = kotlin.collections.List<T?>\n")
                        (sources / "InnerMap.kt").write_text(
                            "package proof.inner\n"
                            "typealias InnerMap<Value, Key> = kotlin.collections.Map<Key, Value>\n")
                        (sources / "UnqualifiedControls.kt").write_text(
                            "package proof.reference\n"
                            "typealias ExternalString<T> = (kotlin.collections.Map<Int, kotlin.collections.List<T?>>) -> Int\n")
                        if renamed_function_chain:
                            (sources / "QualifiedHop.kt").write_text(
                                "package proof.forward\n"
                                "import proof.target.StringRoot as RenamedFunction\n"
                                "typealias QualifiedHop<T> = RenamedFunction<proof.wrapper.ProjectList<T>, kotlin.Int>\n")
                            with (sources / "QualifiedChain.kt").open("a") as aliases:
                                aliases.write("typealias QualifiedUnused<T> = proof.unused.UnusedHop<T>\n")
                            (sources / "UnusedHop.kt").write_text(
                                "package proof.unused\n"
                                "import proof.target.StringRoot as RenamedFunction\n"
                                "import proof.target.StringRoot as UnusedName\n"
                                "typealias UnusedHop<T> = RenamedFunction<proof.wrapper.ProjectList<T>, kotlin.Int>\n")
                        if combined_rename_chain:
                            (sources / "QualifiedHop.kt").write_text(
                                "package proof.forward\n"
                                "import proof.target.StringRoot as RenamedFunction\n"
                                "import proof.wrapper.ProjectList as RenamedWrapper\n"
                                "typealias QualifiedHop<T> = RenamedFunction<RenamedWrapper<T>, kotlin.Int>\n")
                            (sources / "UnusedHop.kt").write_text(
                                "package proof.unused\n"
                                "import proof.target.StringRoot as RenamedFunction\n"
                                "import proof.wrapper.ProjectList as RenamedWrapper\n"
                                "import proof.wrapper.ProjectList as UnusedWrapper\n"
                                "typealias UnusedHop<T> = RenamedFunction<RenamedWrapper<T>, kotlin.Int>\n")
                        if multiline_chain:
                            (sources / "QualifiedChain.kt").write_text(
                                "package proof.reference\n"
                                "typealias QualifiedChain<T> =\n"
                                "    proof.forward.QualifiedHop<T>\n"
                                "private typealias QualifiedPrivate<T> =\n"
                                "    proof.forward.QualifiedHop<T>\n")
                            (sources / "QualifiedHop.kt").write_text(
                                "package proof.forward\n"
                                "typealias QualifiedHop<T> = proof.target.StringRoot<\n"
                                "    proof.wrapper.ProjectList<T>, // nested collection\n"
                                "    kotlin.Int\n"
                                ">\n")
                            (sources / "ProjectList.kt").write_text(
                                "package proof.wrapper\n"
                                "typealias ProjectList<T> = proof.inner.InnerMap<\n"
                                "    proof.items.ProjectItems<T>,\n"
                                "    kotlin.Int\n"
                                ">\n")
                            (sources / "QualifiedRoots.kt").write_text(
                                "package proof.target\n"
                                "typealias StringRoot<T, R> = (\n"
                                "    T\n"
                                ") -> R\n")
                        if default_collection_chain:
                            (sources / "ProjectItems.kt").write_text(
                                "package proof.items\ntypealias ProjectItems<T> = List<Set<T?>>\n")
                            (sources / "InnerMap.kt").write_text(
                                "package proof.inner\ntypealias InnerMap<Value, Key> = Map<Key, Value>\n")
                            with (sources / "QualifiedChain.kt").open("a") as aliases:
                                aliases.write("typealias QualifiedShadow<T> = proof.forward.ShadowHop<T>\n")
                            with (sources / "QualifiedHop.kt").open("a") as aliases:
                                aliases.write(
                                    "typealias ShadowHop<T> = proof.target.StringRoot<proof.shadow.ShadowItems<T>, kotlin.Int>\n")
                            (sources / "ShadowItems.kt").write_text(
                                "package proof.shadow\nclass List<T>\ntypealias ShadowItems<T> = List<T>\n")
                        if imported_collection_chain:
                            (sources / "ProjectList.kt").write_text(
                                "package proof.wrapper\n"
                                "import proof.inner.InnerMap\nimport proof.items.ProjectItems\n"
                                "typealias ProjectList<T> = InnerMap<ProjectItems<T>, kotlin.Int>\n")
                            (sources / "ProjectItems.kt").write_text(
                                "package proof.items\ntypealias ProjectItems<T> = LocalItems<T>\n")
                            (sources / "LocalItems.kt").write_text(
                                "package proof.items\ntypealias LocalItems<T> = kotlin.collections.List<kotlin.collections.Set<T?>>\n")
                            (sources / "InnerMap.kt").write_text(
                                "package proof.inner\nimport kotlin.collections.Map\n"
                                "typealias InnerMap<Value, Key> = Map<Key, Value>\n")
                        if renamed_collection_chain:
                            (sources / "ProjectList.kt").write_text(
                                "package proof.wrapper\n"
                                "import proof.inner.InnerMap as ImportedMap\n"
                                "import proof.items.ProjectItems as ImportedItems\n"
                                "typealias ProjectList<T> = ImportedMap<ImportedItems<T>, kotlin.Int>\n")
                            (sources / "InnerMap.kt").write_text(
                                "package proof.inner\nimport kotlin.collections.Map as BuiltinMap\n"
                                "typealias InnerMap<Value, Key> = BuiltinMap<Key, Value>\n")
                    if mode == "kbudgetaliascallablereference":
                        (sources / "ExternalAlias.kt").write_text(
                            "package proof.reference\ntypealias External = (Int) -> Int\n")
                    if mode in ("kbudgetexternalcallablereference", "kbudgetchaincallablereference", "kbudgetgenericcallablereference"):
                        aliases = ("typealias ExternalInt = (Int) -> Int\n"
                                   "typealias ExternalString = (String) -> Int\n")
                        if mode == "kbudgetchaincallablereference":
                            aliases = ("typealias IntRoot = (Int) -> Int\n"
                                       "typealias StringRoot = (String) -> Int\n"
                                       "typealias IntMiddle = IntRoot\n"
                                       "typealias StringMiddle = StringRoot\n"
                                       "typealias ExternalInt = IntMiddle\n"
                                       "typealias ExternalString = StringMiddle\n")
                        late = "typealias ExternalLate = (Int) -> Int"
                        if mode == "kbudgetgenericcallablereference":
                            aliases = ("typealias ExternalInt<T> = (T) -> Int\n"
                                       "typealias ExternalString<T, R> = (T) -> R\n")
                            late = "typealias ExternalLate<T> = (T) -> Int"
                        (sources / "Alias.kt").write_text("package proof.reference\n" + aliases)
                        (sources / "ZZOmittedAlias.kt").write_text(
                            "package proof.reference\n// " + "x" * 16_384 + "\n" + late + "\n")
                    if mode in ("kbudgethopsreference", "kbudgetgenerichopsreference",
                                "kbudgetpackagehopsreference", "kbudgetpermutedhopsreference",
                                "kbudgetfixedhopsreference", "kbudgetwrappedhopsreference",
                                "kbudgetcustomhopsreference", "kbudgetmappedhopsreference",
                                "kbudgetnestedhopsreference", "kbudgetgraphhopsreference",
                                "kbudgetqualifiedaliasreference", "kbudgetrenamedexpectedalias"):
                        package_hops = mode == "kbudgetpackagehopsreference"
                        permuted_hops = mode == "kbudgetpermutedhopsreference"
                        fixed_hops = mode == "kbudgetfixedhopsreference"
                        expanded_roots = fixed_hops or wrapped_hops
                        generic_hops = mode != "kbudgethopsreference"
                        hop_package = "proof.reference" if package_hops else "proof.middle"
                        hop_imports = ("" if package_hops else
                                       "import proof.middle.IntHop\nimport proof.middle.StringHop\n")
                        late_import = "" if package_hops else "import proof.middle.LateHop\n"
                        private_alias = "private typealias PrivateInt<T> = IntHop<T>\n" if package_hops else ""
                        single = "<T>" if generic_hops else ""
                        pair = "<T, R>" if generic_hops else ""
                        forwarded_pair = "<R, T>" if permuted_hops else pair
                        int_root_formals = pair if expanded_roots else single
                        int_root_arguments = "<T, T>" if fixed_hops else single
                        string_hop_formals = single if expanded_roots else pair
                        string_root_arguments = "<T, kotlin.Int>" if fixed_hops else forwarded_pair
                        extra_alias = ""
                        extra_hops = ""
                        late_hop = "LateHop"
                        if wrapped_hops:
                            int_root_arguments = "<T?, kotlin.Int>"
                            string_root_arguments = "<kotlin.collections.List<T>, kotlin.Int>"
                            hop_imports += "import proof.middle.CustomHop\n"
                            extra_alias = "typealias ExternalCustom<T> = CustomHop<T>\n"
                            extra_hops = ("typealias CustomList<T> = kotlin.collections.List<T>\n"
                                          "typealias CustomHop<T> = StringRoot<CustomList<T>, kotlin.Int>\n")
                        if custom_hops:
                            string_root_arguments = "<proof.wrapper.ProjectList<T>, kotlin.Int>"
                            late_hop = "MissingHop"
                            late_import = "import proof.missing.MissingHop\n"
                            (sources / "MissingWrapperHop.kt").write_text(
                                "package proof.missing\nimport proof.target.StringRoot\n"
                                "typealias MissingHop<T> = StringRoot<proof.late.LateList<T>, kotlin.Int>\n")
                            (sources / "ProjectList.kt").write_text(
                                "package proof.wrapper\ntypealias ProjectList<T> = proof.inner.InnerList<T>\n")
                            (sources / "InnerList.kt").write_text(
                                "package proof.inner\ntypealias InnerList<Input> = kotlin.collections.List<Input>\n")
                            (sources / "LateList.kt").write_text(
                                "package proof.late\ntypealias LateList<T> = proof.inner.OmittedList<T>\n")
                            (sources / "ZZOmittedWrapper.kt").write_text(
                                "package proof.inner\n// " + "x" * 16_384
                                + "\ntypealias OmittedList<T> = kotlin.collections.List<T>\n")
                        if mapped_hops:
                            value_type = "kotlin.collections.List<T?>" if nested_hops else "T"
                            if graph_hops:
                                value_type = "proof.items.ProjectItems<T>"
                                (sources / "ProjectItems.kt").write_text(
                                    "package proof.items\ntypealias ProjectItems<T> = kotlin.collections.List<T?>\n")
                                (sources / "LateList.kt").write_text(
                                    "package proof.late\n"
                                    "typealias LateList<T> = kotlin.collections.Map<kotlin.Int, proof.inner.OmittedList<T>>\n")
                            (sources / "ProjectList.kt").write_text(
                                "package proof.wrapper\n"
                                f"typealias ProjectList<T> = proof.inner.InnerMap<{value_type}, kotlin.Int>\n")
                            (sources / "InnerList.kt").write_text(
                                "package proof.inner\ntypealias InnerMap<Value, Key> = kotlin.collections.Map<Key, Value>\n")
                        if nested_hops:
                            extra_hops = (
                                "private typealias CustomList<T> = kotlin.collections.Map<kotlin.Int, kotlin.collections.List<T?>>\n"
                                "typealias CustomHop<T> = StringRoot<proof.middle.CustomList<T>, kotlin.Int>\n")
                        if graph_hops:
                            extra_hops = (
                                "private typealias PrivateItems<T> = kotlin.collections.List<T?>\n"
                                "typealias CustomList<T> = kotlin.collections.Map<kotlin.Int, proof.middle.PrivateItems<T>>\n"
                                "typealias CustomHop<T> = StringRoot<proof.middle.CustomList<T>, kotlin.Int>\n")
                        if qualified_alias:
                            extra_alias += "private typealias ExternalPrivate<T> = StringHop<T>\n"
                        single_input = "T" if generic_hops else "Int"
                        single_output = "R" if expanded_roots else "Int"
                        pair_input = "T" if generic_hops else "String"
                        pair_output = "R" if generic_hops else "Int"
                        (sources / "Alias.kt").write_text(
                            f"package proof.reference\n{hop_imports}"
                            f"typealias ExternalInt{single} = IntHop{single}\n"
                            f"typealias ExternalString{string_hop_formals} = StringHop{string_hop_formals}\n"
                            f"{private_alias}{extra_alias}")
                        (sources / "ZZLateRootAlias.kt").write_text(
                            f"package proof.reference\n{late_import}"
                            f"typealias ExternalLate{single} = {late_hop}{single}\n")
                        (sources / "Hops.kt").write_text(
                            f"package {hop_package}\nimport proof.target.IntRoot\nimport proof.target.StringRoot\n"
                            f"typealias IntHop{single} = IntRoot{int_root_arguments}\n"
                            f"typealias StringHop{string_hop_formals} = StringRoot{string_root_arguments}\n{extra_hops}")
                        (sources / "Roots.kt").write_text(
                            "package proof.target\n"
                            f"typealias IntRoot{int_root_formals} = ({single_input}) -> {single_output}\n"
                            f"typealias StringRoot{pair} = ({pair_input}) -> {pair_output}\n")
                        (sources / "ZZOmittedAlias.kt").write_text(
                            f"package {hop_package}\nimport proof.target.IntRoot\n// " + "x" * 16_384
                            + f"\ntypealias LateHop{single} = IntRoot{int_root_arguments}\n")
                    receiver = ""
                    if mode in ("kbudgetboundcallablereference", "kbudgetlocalboundreference", "kbudgetclassifierreference",
                                "kbudgetqualifiedclassifierreference", "kbudgetrenamedclassifierreference",
                                "kbudgetaliasreceiverreference", "kbudgettypedreferenceinitializer",
                                "kbudgetinferredreceiver"):
                        receiver = "ExtensionReceiver."
                        (sources / "Receivers.kt").write_text(
                            "package proof.reference\nclass ExtensionReceiver\n"
                            "class MemberReceiver {\n"
                            "    fun referencePick(value: Any): Int = 0\n"
                            "    fun referencePick(value: String): Int = value.length\n"
                            + ("    fun referencePick(): Int = 7\n" if mode == "kbudgettypedreferenceinitializer" else "")
                            + "}\n")
                    if mode in ("kbudgetqualifiedclassifierreference", "kbudgetrenamedclassifierreference",
                                "kbudgetaliasreceiverreference", "kbudgettypedreferenceinitializer"):
                        (sources / "OtherReceiver.kt").write_text("package proof.other\nclass ExtensionReceiver\n")
                    if mode == "kbudgetboundcallablereference":
                        (sources / "BoundConsumer.kt").write_text(
                            "package proof.reference\nfun consumeReference(callback: (Int) -> Int): Int = callback(7)\n"
                            "class IndexedReferenceRegistry {\n"
                            "    operator fun get(callback: (Int) -> Int): Int = callback(7)\n"
                            "    operator fun set(slot: Int, callback: (Int) -> Int) {}\n"
                            "    infix fun onEvent(callback: (Int) -> Int): Int = callback(7)\n"
                            "    operator fun plus(callback: (Int) -> Int): Int = callback(7)\n"
                            "    operator fun rangeUntil(callback: (Int) -> Int): Int = callback(7)\n"
                            "}\n")
                    if mode == "kbudgetinferredreceiver":
                        (sources / "OtherFactory.kt").write_text(
                            "package proof.factory\nfun ExtensionReceiver(): proof.reference.ExtensionReceiver = "
                            "proof.reference.ExtensionReceiver()\n")
                    for index in range(260):
                        (sources / f"Filler{index:03}.kt").write_text(
                            f"package proof.reference\nfun unrelatedReference{index:03}() = {index}\n")
                    overloads = (("AAny", "Any", "2"), ("ZInt", "Int", "value"),
                                 ("ZString", "String", "value.length"))
                    if wrapped_hops:
                        type_name = "kotlin.collections.List<String>"
                        if mapped_hops:
                            value_type = "kotlin.collections.List<String?>" if nested_hops else "String"
                            if default_collection_chain:
                                value_type = "kotlin.collections.List<kotlin.collections.Set<String?>>"
                            type_name = f"kotlin.collections.Map<Int, {value_type}>"
                        overloads = (("AAny", "Any?", "2"), ("ZInt", "Int?", "value ?: 0"),
                                     ("ZString", type_name, "value.size"))
                    for file, kind, result in overloads:
                        (sources / f"{file}.kt").write_text(
                            f"package proof.reference\nfun {receiver}referencePick(value: {kind}): Int = {result}\n")
                elif mode == "kobjectextensioncompletion":
                    (project / "scripts/ObjectExtensions.kt").write_text("""package audit.objectext

object Holder {
    object Extensions {
        fun String.render(value: Int): String = this + value
        val String.menuLevel: Int get() = length
        private fun String.hidden(): Int = length
        fun Int.wrong(): Int = this
    }
}
fun String.menuTopLevel(): Int = length
""")
                elif mode == "ktypeannotationlookup":
                    (project / "scripts/EditorModels.kt").write_text("""package sdk.editor.models

class RouteProfile(val revision: Int)
typealias SelectedProfile = RouteProfile
class Parent {
    class Child
}
class Outer {
    class Middle {
        class Leaf
        companion object {
            val mark = 7
            fun create() = Leaf()
        }
    }
}
class `object` {
    class Middle {
        class Leaf
    }
}
""")
                    (project / "scripts/Decoys.kt").write_text("""package sdk.editor.decoys

class RouteProfile
class SelectedProfile
class Outer
""")
                elif mode in ("kanalysismemberlookup", "kanalysisconditionalcall", "kanalysissafeargument", "kanalysisreadargument", "kanalysisindexargument", "kanalysislocalreadargument", "kanalysisstringtemplateargument", "kanalysisexplicitreadargument", "kanalysiselvisargument", "kanalysisbranchargument", "kanalysiscallreceiver", "kanalysissmartcastargument"):
                    (project / "scripts/AnalysisMembers.kt").write_text("""package sdk.editor.members

class Outer {
    class Palette {
        fun format(value: Int): String = "number"
        fun format(value: String): String = "text"
        fun ambiguous(value: Int?): String = "number"
        fun ambiguous(value: String?): String = "text"
        private fun hidden(value: Int): String = "hidden"
        fun captionFor(value: Int): String = value.toString()
        fun formatOptional(value: Int?): String = "optional number"
        fun formatOptional(value: String?): String = "optional text"
        val title: String = "title"
        val descriptor: Caption = Caption()
        val maybeTitle: String? = "stable"
        var looseTitle: String? = "mutable"
    }
    class Caption {
        val text: String = "caption"
        private val hiddenText: String = "hidden"
    }
}
""")
                elif mode == "kanalysisconstructorlookup":
                    (project / "scripts/AnalysisConstructors.kt").write_text("""package sdk.editor.constructors

class Outer {
    class Preset(val level: Int, val label: String = "auto") {
        constructor(label: String) : this(0, label)
    }
}
class Ambiguous {
    constructor(level: Int?)
    constructor(label: String?)
}
class HiddenPreset private constructor(val level: Int)
""")
                elif mode == "kanalysisextensionlookup":
                    (project / "scripts/AnalysisExtensions.kt").write_text("""package sdk.editor.extensions

fun <T : CharSequence> List<T>.render(level: Int): String = "list"
fun String.render(level: Int): String = "text"
fun String.ambiguous(level: Int?): String = "number"
fun String.ambiguous(level: String?): String = "text"
private fun String.hidden(level: Int): String = "hidden"
""")
                elif mode == "kanalysiscontextlookup":
                    (project / "scripts/AnalysisContexts.kt").write_text("""package model.context

class Choice<T>(val value: T)
class Env
class Token
context(choice: Choice<T>)
fun <T> String.render(formatter: (T) -> String): String = formatter(choice.value)

context(env: Env, token: Token)
fun String.command(value: Int): String = "$this$env$token$value"
context(env: Env, token: Token)
fun String.command(value: String): String = this + env + token + value
context(env: Env)
val String.title: String get() = this + env
""")
                elif mode == "kanalysiscontextcall":
                    (project / "scripts/AnalysisContextCalls.kt").write_text("""package model.contextcalls

class Env
class Token
// Types shared by the candidate overloads.

context(env: Env, token: Token)
fun inspect(value: Int): String = "$env$token$value"
context(env: Env, token: Token)
fun inspect(value: String): String = value + env + token
context(env: Env, token: Token)
private fun hidden(value: Int): String = "$env$token$value"

class Reader {
    context(env: Env, token: Token)
    fun read(value: Int): String = "$env$token$value"
    context(env: Env, token: Token)
    fun read(value: String): String = value + env + token
}
""")
                elif mode == "kanalysisexplicittypelookup":
                    (project / "scripts/AnalysisExplicitTypes.kt").write_text("""package model.explicit

fun <T : Number> choose(value: Int): String = "int"
fun <T : Number> choose(value: String): String = "text"
private fun <T : Number> hidden(value: Int) = value
fun <T : Number, U> String.decorate(value: Int) = this + value

class Reader {
    fun <T> read(value: String) = value
}
class Store<T : Number>(value: Int) {
    constructor(value: String) : this(value.length)
}
""")
                elif mode == "kanalysisextensionreference":
                    (project / "scripts/AnalysisExtensionReferences.kt").write_text("""package model.extrefs

fun String.decorate(value: Int): String = this + value
fun String.decorate(value: String): String = this + value
fun CharSequence.describe(): Int = length
val CharSequence.caption: Int get() = length
private fun String.hidden(value: Int) = this + value
""")
                elif mode == "kanalysiscallablereference":
                    (project / "scripts/AnalysisCallableReferences.kt").write_text("""package model.refs

fun choose(value: Int): Int = value
fun choose(value: String): Int = value.length
private fun hidden(value: String): Int = value.length

class Owner {
    fun pick(value: String): Int = value.length
    val label: String = "owner"
}

class Preset(val number: Int) {
    constructor(value: String) : this(value.length)
}

fun consumeText(action: (String) -> Int, count: Int = 1): Int = action("sample") * count
fun consumeNumber(action: (Int) -> Int): Int = action(7)
fun consumePreset(factory: (String) -> Preset): Preset = factory("sample")
fun consumeEither(action: (String) -> Int, tag: String?): Int = action(tag.orEmpty())
fun consumeEither(action: (Int) -> Int, tag: Int?): Int = action(tag ?: 0)
""")
                elif mode == "kanalysisextensionpropertylookup":
                    (project / "scripts/AnalysisExtensionProperties.kt").write_text("""package sdk.editor.extensionproperties

val <T : CharSequence> List<T>.title: String
    get() = "list"
val String.title: String get() = "text"
private val String.hidden: String get() = "hidden"
interface Left
interface Right
class Both : Left, Right
val Left.conflict: String get() = "left"
val Right.conflict: String get() = "right"
var String.editable: Int
    get() = length
    set(value) { check(value >= 0) }
""")
                elif mode in ("kannotationnamelookup", "kannotationcompletion"):
                    (project / "scripts/EditorAnnotations.kt").write_text("""package audit.tags
@Target(AnnotationTarget.FUNCTION, AnnotationTarget.PROPERTY_GETTER)
annotation class AuditTag(val level: Int = 0)
private annotation class HiddenTag
@Target(AnnotationTarget.CLASS)
annotation class AuditClassOnly
class AuditOrdinary
""")
                    (project / "scripts/OtherAnnotations.kt").write_text("""package audit.decoy
annotation class AuditTag(val level: Int = 0)
""")
                elif mode == "kconstructoraliasargumentlabels":
                    (project / "scripts/ConstructorAliasLabels.kt").write_text("""package audit.construct
class Holder<T>(
    val details: T,
)
typealias TextHolder = Holder<String>
class Panel(
    val detailId: Int,
) {
    constructor(
        details: String,
    ) : this(details.length)
}
typealias PanelAlias = Panel
class Either private constructor(val size: Long) {
    constructor(details: String?) : this(details?.length?.toLong() ?: 0L)
    constructor(details: Int?) : this(details?.toLong() ?: 0L)
}
typealias AmbiguousAlias = Either
""")
                elif mode == "kinheritedargumentlabels":
                    (project / "scripts/InheritedArgumentLabels.kt").write_text("""package audit.members
open class Parent<T> {
    fun inspect(details: T): T = details
    fun inspect(detailDepth: Int): String = detailDepth.toString()
}
class Panel : Parent<String>()
interface Named<T> {
    fun show(details: T): T = details
}
class NamedPanel : Named<String>
fun neutral(detailValue: String): Int = detailValue.length
interface First<T> { fun choose(details: T): T }
interface Second<T> { fun choose(details: T): T }
abstract class Both : First<String>, Second<String>
""")
                elif mode == "kdelegatedargumentlabels":
                    (project / "scripts/DelegatedLabels.kt").write_text("""package audit.construct
open class Panel(
    val details: String,
)
fun neutral(detailValue: String): Int = detailValue.length
""")
                elif mode in ("kannotationvararglabels", "kquotedlabelmiddle", "kquotedlabelglyphs"):
                    (project / "scripts/AnnotationVarargLabels.kt").write_text("""package audit.tags
@Target(AnnotationTarget.FUNCTION, AnnotationTarget.PROPERTY_GETTER)
annotation class CollectionTag(
    vararg val names: String,
    val note: String = "",
)
typealias CollectionAlias = CollectionTag
fun ordinary(nameCode: Int): Int = nameCode
@Target(AnnotationTarget.FUNCTION, AnnotationTarget.PROPERTY_GETTER)
annotation class QuotedTag(
    vararg val `search keys`: String,
    val `when`: String = "",
)
typealias QuotedAlias = QuotedTag
fun trace(
    `trace id`: String,
): Int = `trace id`.length
fun submit(`channel route name`: String): Int = `channel route name`.length
@Target(AnnotationTarget.FUNCTION, AnnotationTarget.PROPERTY_GETTER)
annotation class PunctuatedTag(val `search-keys`: String = "", vararg val `range-filter+limit`: String)
typealias PunctuatedAlias = PunctuatedTag
fun owners(`owner!trace-id`: String): Int = `owner!trace-id`.length
@Target(AnnotationTarget.FUNCTION, AnnotationTarget.PROPERTY_GETTER)
annotation class TabLabel(vararg val `trace\tkeys+limit`: String)
typealias TabAlias = TabLabel
fun tabLabel(`trace\tkeys`: String): Int = `trace\tkeys`.length
fun composedLabel(`cafe\u0301Keys`: String): Int = `cafe\u0301Keys`.length
@Target(AnnotationTarget.FUNCTION, AnnotationTarget.PROPERTY_GETTER)
annotation class UnicodeLabel(vararg val `re\u0301sume\u0301-keys`: String)
typealias UnicodeLabelAlias = UnicodeLabel
fun singleQuoteLabel(`search'keys`: String): Int = `search'keys`.length
fun balancedQuoteLabel(`owner'a'keys`: String): Int = `owner'a'keys`.length
@Target(AnnotationTarget.FUNCTION, AnnotationTarget.PROPERTY_GETTER)
annotation class DoubleQuoteLabel(vararg val `search"keys`: String)
typealias DoubleQuoteAlias = DoubleQuoteLabel
fun nonbreakingLabel(`trace\u00a0keys`: String): Int = `trace\u00a0keys`.length
fun dashLabel(`trace\u2013keys`: String): Int = `trace\u2013keys`.length
@Target(AnnotationTarget.FUNCTION, AnnotationTarget.PROPERTY_GETTER)
annotation class MiddleDotLabel(vararg val `trace\u00b7keys+limit`: String)
typealias MiddleDotAlias = MiddleDotLabel
fun mixedGlyphs(`trace€🚀∑、 keys`: String) = `trace€🚀∑、 keys`.length
@Target(AnnotationTarget.PROPERTY_GETTER)
annotation class SymbolLabel(vararg val `🚀move→keys+limit`: String)
typealias SymbolAlias = SymbolLabel
fun edgeLabel(`-9trace keys+`: String) = `-9trace keys+`.length
""")
                elif mode == "kannotationargumentlabels":
                    (project / "scripts/AnnotationLabels.kt").write_text("""package audit.tags
@Target(AnnotationTarget.FUNCTION, AnnotationTarget.PROPERTY_GETTER)
annotation class AuditTag(
    val details: String = "",
    val depth: Int = 0,
)
typealias AuditAlias = AuditTag
fun refine(detailValue: String): Int = detailValue.length
""")
                elif mode == "knamedargumentcompletion":
                    (project / "scripts/CallOptions.kt").write_text("""package editor.options

fun configureText(seed: Int, optionTimeout: Int, optionTheme: String = "dark") = seed + optionTimeout + optionTheme.length
class Panel(val layoutWidth: Int, val layoutHeight: Int = 10)
class Preferences {
    fun apply(marker: Int, presetWidth: Int) = marker + presetWidth
    fun apply(marker: String, presetName: String) = marker + presetName
}
fun unrelated(edge: Int, optionForeign: Int) = edge + optionForeign
""")
                elif mode == "kannotationpackages":
                    (project / "scripts/LocalAnnotations.kt").write_text("""package test.project
@Target(AnnotationTarget.FUNCTION)
annotation class ProjectMarker
private annotation class ProjectHidden
@Target(AnnotationTarget.CLASS)
annotation class ProjectOnlyClass
class Scope { annotation class ProjectNested }
typealias InspectLabel = ProjectMarker
typealias InspectLabelInvalid = Int
typealias InspectLabelWrong = ProjectOnlyClass
private typealias InspectLabelPrivate = ProjectMarker
""")
                    (project / "scripts/SessionAnnotations.kt").write_text("""package editor.labels
@Target(AnnotationTarget.FUNCTION, AnnotationTarget.PROPERTY_GETTER)
annotation class SessionMarker(val level: Int = 0)
private annotation class SessionHidden
@Target(AnnotationTarget.CLASS)
annotation class SessionClassOnly
class SessionOrdinary
class Scope { annotation class SessionNested }
typealias ReviewStamp = SessionMarker
typealias ReviewStampWrong = SessionClassOnly
typealias ReviewStub = SessionOrdinary
""")
                    (project / "scripts/DecoyAnnotations.kt").write_text("""package editor.labels.other
annotation class SessionMarker(val level: Int = 0)
annotation class SessionForeign
typealias ReviewStray = SessionForeign
""")
                elif mode == "kimportlookup":
                    (project / "scripts/EditorImportModel.kt").write_text("""package sdk.editor.config

private const val hiddenSetting = 9
val String.answerSize: Int get() = length
fun uniqueSetting() = 17
fun overloadSetting(value: Int) = value
fun overloadSetting(value: String) = value.length

class Profile
typealias ActiveProfile = Profile

class Outer {
    class Middle {
        annotation class Mark
    }
    private class HiddenProfile
}

object Theme {
    val accent = 3
    fun format(value: Int) = value
    private val hidden = 0
    fun overloaded(value: Int) = value
    fun overloaded(value: String) = value.length
}

class Palette {
    companion object Options {
        const val text = "bright"
    }
}

enum class ViewState {
    READY, BUSY
}
""")
                    (project / "scripts/ImportDecoys.kt").write_text("""package sdk.editor.unrelated

class Profile
class Outer {
    class Middle {
        annotation class Mark
    }
}
object Theme {
    val accent = 99
}
""")
                elif mode in ("kfunctionvaluelookup", "kanalysisfunctionvaluelookup"):
                    (project / "scripts/FunctionValueModel.kt").write_text(
                        "package audit.values\nval indexedCallback: (Int) -> Int = { it + 3 }\n")
                elif mode in ("kparameterlookup", "kanalysisnamedargumentlookup"):
                    (project / "scripts/NamedCallModel.kt").write_text("""package audit.named
fun choose(
    level: Int,
    format: String,
) = level
fun choose(
    level: String,
    format: Int,
) = format
fun nullableChoice(level: String?) = 1
fun nullableChoice(level: Int?) = 2
class NamedDestination(
    val detail: Int,
)
fun gather(
    vararg samples: Int,
    factor: Int = 1,
) = samples.sum() * factor
fun gather(
    vararg samples: String,
    factor: Int = 1,
) = samples.joinToString().length * factor
data class CopyState(
    val health: Int,
    val label: String,
) {
    fun copy(
        health: String,
    ): CopyState = CopyState(health.length, "")
}
data class Content<T>(
    val element: T,
)
""")
                elif mode == "kbareexpressioncompletion":
                    prepare_bare_expression_imports(project)
                elif mode == "kindexedconstructoraliases":
                    (project / "scripts/ConstructorAliases.kt").write_text("""package test.project
class IndexedCard(val title: String) {
    constructor(id: Int) : this(id.toString())
}
typealias AgendaText = IndexedCard
class IndexedNumber(val id: Int)
typealias AgendaTextNumber = IndexedNumber
""")
                    (project / "scripts/ExternalConstructorAliases.kt").write_text("""package model.refs
class IndexedPanel(val id: Int) {
    constructor(text: String) : this(text.length)
}
typealias PanelAlias = IndexedPanel
""")
                elif mode == "kindexednestedsingletons":
                    (project / "scripts/NestedSingletons.kt").write_text("""package model.nodes
interface Mode
object KnownDisplay : Mode
class Panel {
    object Display : Mode
    data object Disabled : Mode
    object DisplayWrong
    class DisplayClass {
        companion object : Mode
    }
    private object HiddenMode : Mode
}
""")
                elif mode == "kcalllambdacompletion":
                    (project / "scripts/TrailingLambdaCalls.kt").write_text("""package workflow.callbacks
fun <T> qualifiedFormat(body: (T) -> Int): Int = 1
fun qualifiedForeign(body: (String) -> Int): Int = body("wrong")
private fun hiddenFormat(body: (Int) -> Int): Int = body(2)
fun ambiguousFormat(body: (Int) -> Int): Int = body(2)
fun ambiguousFormat(body: (String) -> Int): Int = body("ambiguous")
fun <T> String.extensionFormat(seed: Int, body: (T) -> Int): Int = seed
fun String.extensionForeign(seed: Int, body: (String) -> Int): Int = seed
""")
                elif mode == "kqualifiedpackagecalls":
                    (project / "scripts/PackageCalls.kt").write_text("""package editor.assets
fun zoneLookup(id: Int): String = id.toString()
fun zoneLocal(text: String): String = text
private fun zoneLocked(id: Int): String = id.toString()
fun zoneLost(id: Int): Int = id
fun areaTitle(): String = "area"
val zoneCaption: String = "visible value"
val zoneCapacity: Int = 7
private val zoneCache: String = "private value"
""")
                    (project / "scripts/OtherPackageCalls.kt").write_text("""package editor.other
fun zoneLocation(id: Int): String = id.toString()
""")
                elif mode == "kindexedbarepackages":
                    (project / "scripts/PackageValues.kt").write_text("""package test.project
val groupTitle: String = "visible"
val groupNumber: Int = 3
private val groupHidden: String = "private"
class Holder(val groupConstructor: String) {
    val groupMember: String = groupConstructor
}
fun siblingFind(value: String): String = value
fun siblingFilter(value: Int): String = value.toString()
class StageCabin(val number: Int)
class StageCastle(val name: String)
private class StageCamp(val number: Int)
class StageGeneric<T>(val value: T)
class StageGem(val value: String)
interface TerrainRole
object TerrainCache : TerrainRole
object TerrainColor
private object TerrainCamera : TerrainRole
class TerrainCastle : TerrainRole
class Shelf
val Shelf.shelfCaption: String get() = "caption"
val Shelf.shelfCapacity: Int get() = 9
private val Shelf.shelfCamera: String get() = "private"
val Int.shelfCaret: String get() = "different receiver"
val ((Int) -> String).renderCount: Int get() = this(2).length
val ((Int) -> String).renderCase: String get() = this(2)
val ((String) -> Int).renderCost: Int get() = this("no")
private val ((Int) -> String).renderCache: Int get() = 0
val packageCapAlpha = 1
val packageCapBeta = 2
val packageCapGamma = 3
val packageCapDelta = 4
val packageCapEpsilon = 5
""")
                    (project / "scripts/PackageAliases.kt").write_text("""package test.project
typealias StageCaptain = StageCabin
""")
                    (project / "scripts/WildcardValues.kt").write_text("""package editor.assets
val zoneName: String = "north"
val zoneNumber: Int = 7
private val zoneHidden: String = "internal"
class TownTower private constructor(val height: Double) {
    constructor(stories: Int) : this(stories.toDouble())
}
class TownTownhouse(val height: Int)
private class TownTownPrefab(val height: Int)
interface RouteRole
data object RouteBeacon : RouteRole
object RouteBridge
private object RouteBell : RouteRole
class RouteBase : RouteRole
val <T> kotlin.collections.List<T>?.wardLimit: Int get() = this?.size ?: 0
val <T> List<T>?.wardLabel: String get() = "different type"
val String.wardLedger: Int get() = length
private val <T> List<T>?.wardLock: Int get() = 0
fun ((Int) -> String).stampText(value: Int): Int = this(value).length
fun ((Int) -> String).stampTopic(value: String): Int = value.length
fun ((String) -> Int).stampTrack(value: Int): Int = this(value.toString())
private fun ((Int) -> String).stampTiny(value: Int): Int = value
""")
                    (project / "scripts/WildcardDecoy.kt").write_text("""package editor.assets.hidden
val zoneOutside: String = "different package"
""")
            else:
                subprocess.run(["cp", "-cR", ROOT / "test-project", project], check=True)
            settings = project / "project.godot"
            if mode == "kmixederrors":
                with settings.open("a") as config:
                    config.write('\n[editor]\nrun/main_run_args="--headless"\n')
            if mode == "knativehighlight":
                (project / "native_highlight_probe.gd").write_text("extends Node # orange\n")
            env = dict(os.environ, GODOT_KOTLIN_EDITOR_PROBE=mode)
            if args.compiler_context:
                env["GODOT_KOTLIN_EDITOR_PROBE_FOCUS"] = "compiler_context"
            elif args.skip_compiler_context and env.get("GODOT_KOTLIN_EDITOR_PROBE_FOCUS") == "compiler_context":
                env.pop("GODOT_KOTLIN_EDITOR_PROBE_FOCUS")
            if analysis:
                for key in tuple(env):
                    if key.startswith("GODOT_KOTLIN_COMPLETION_"):
                        del env[key]
                env.update(GODOT_KOTLIN_COMPLETION_HOST=str(ROOT / "binding/compiler-tools/editor-completion/host.py"),
                           GODOT_KOTLIN_COMPLETION_ANALYSIS_API_DIR=str(args.analysis_api_dir.resolve()),
                           GODOT_KOTLIN_COMPLETION_ANALYSIS_API_TRACE="1",
                           GODOT_KOTLIN_COMPLETION_ANALYSIS_HOSTED=env.get("GITHUB_ACTIONS", ""),
                           **helper_env)
                if mode == "kanalysisnamedargumentlookup":
                    env["GODOT_KOTLIN_EDITOR_PROBE_FOCUS"] = "named_arguments"
            elif mode in source_modes:
                env = {key: value for key, value in env.items() if not key.startswith("GODOT_KOTLIN_COMPLETION_")}
                env["GODOT_KOTLIN_COMPLETION_HOST"] = str(ROOT / "binding/compiler-tools/editor-completion/host.py")
                if mode in ("kbudgetpsielvisreceiver", "kbudgetpsiconditionalreceiver", "kbudgetpsitryreceiver", "kbudgetpsiinferredtry", "kbudgetpsiinferredtrysmall", "kbudgetpsimembership", "kbudgetpsicomparison", "kbudgetpsidirectcallback", "kbudgetpsidelegatemenu"):
                    env["GODOT_KOTLIN_COMPLETION_LARGE_INDEX"] = "1"
                if mode == "kbudgetemptydotcompletion":
                    env["GODOT_KOTLIN_EDITOR_PROBE_FOCUS"] = "over-budget"
                if mode == "kbudgetexternalalias":
                    env["GODOT_KOTLIN_COMPLETION_EXTERNAL_PROJECT"] = str(project.resolve())
                    env["GODOT_KOTLIN_COMPLETION_EXTERNAL_SOURCE_ROOTS"] = str((scratch / "authorized-workspace").resolve())
                if mode in ("kbinaryreferences", "kbinaryaliaschain", "kbinaryparameterizedalias"):
                    env["GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS"] = str(
                        attached_library(scratch, env, check_invalid_sources=False)
                    )
            elif mode == "kcompilercompletion":
                env["GODOT_KOTLIN_COMPLETION_HOST"] = str(ROOT / "binding/compiler-tools/editor-completion/host.py")
                if env.get("GODOT_KOTLIN_EDITOR_PROBE_FOCUS") != "compiler_context":
                    env["GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS"] = str(attached_library(scratch, env))
                env["GODOT_KOTLIN_COMPLETION_BUILD_DIR"] = str(gradle_dependencies(scratch, project, env))
                env["GODOT_KOTLIN_COMPLETION_LARGE_INDEX"] = "1"
                env["GODOT_KOTLIN_COMPLETION_LARGE_INDEX_MIB"] = "12"
                if os.environ.get("GITHUB_ACTIONS") == "true":
                    env["GODOT_KOTLIN_COMPLETION_SLOW_HOST"] = "1"
                sources = project / "p5230-kotlin-sources"
                sources.mkdir()
                (sources / "ProjectExtensions.kt").write_text("""package test.project
fun <T : CharSequence> List<T>.p5230IndexedGeneric() = size
fun <T : Number> List<T>.p5230IndexedWrongBound() = size
val List<String>.p5230IndexedProperty: Int get() = size
""")
                discovered = project / "gradle-custom/native-kotlin"
                discovered.mkdir(parents=True)
                library = discovered / "zz-library"
                library.mkdir()
                (library / "Library.kt").write_text("""package p5231.library
fun List<String>.p5231LibraryLabel() = label()
""")
                (library / "Dependencies.kt").write_text("""package p5231.library
fun label() = intermediateLabel()
""")
                (library / "Intermediate.kt").write_text("""package p5231.library
import p5231.dependency.libraryLabel
fun intermediateLabel() = libraryLabel()
""")
                (library / "Transitive.kt").write_text("""package p5231.dependency
fun libraryLabel() = "library source"
""")
                budget = discovered / "zz-budget"
                budget.mkdir()
                for index in range(280):
                    (budget / f"Budget{index:03}.kt").write_text(
                        f"package p5234.budget\nfun budget{index:03}() = {index}\n")
                # The reachable chain alone exceeds the default expanded 6 MiB budget.
                padding = "// " + "x" * 205_000 + "\n"
                for index in range(33):
                    (budget / f"Chain{index:02}.kt").write_text(
                        f"package p5234.budget\nfun chain{index:02}() = chain{index + 1:02}()\n" + padding)
                (budget / "Chain33.kt").write_text(
                    'package p5234.budget\nfun chain33() = P5243GraphLeaf()\n'
                    'class P5243GraphLeaf { fun p5243LeafResult() = "deep" }\n')
                for index in range(800):
                    (budget / f"Decoy{index:03}.kt").write_text(
                        f"package p5234.budget\nfun p5260PickNoise{index:03}() = {index}\n")
                (budget / "ZZIndexReceiver.kt").write_text(
                    "package p5234.budget\nfun createP5260Subject() = P5260Subject()\n"
                    "class P5260Subject { fun p5260PickExact() = 260 }\n"
                    "class P5260Panel(val current: P5260Subject)\n"
                    "class P5260Fallback { fun p5260PickFallback() = 0 }\n"
                    "fun P5260Panel.resolve(input: Int): P5260Subject = current\n"
                    "fun P5260Panel.resolve(input: Any): P5260Fallback = P5260Fallback()\n")
                # The private refusal target still sorts before the receiver, so the caret's file stays last.
                (budget / "ZZHiddenRefusal.kt").write_text(
                    "package p5234.budget\nprivate fun p5295HiddenTarget() = 295\n")
                prepare_mirror_depth_fixture(project)
                noise = discovered / "aa-unrelated"
                noise.mkdir()
                for index in range(320):
                    (noise / f"File{index}.kt").write_text(f"package p5231.library\nclass Unrelated{index} {{ fun label() = 0 }}\n")
                shutil.copy2(project / "scripts/chain_middle.kt", sources / "DeploymentMirror.kt")
                outside = scratch / "outside-sources"
                outside.mkdir()
                escaped = outside / "Escaped.kt"
                escaped.write_text("package test.project\nfun List<String>.p5230IndexedEscape() = size\n")
                (sources / "Escaped.kt").symlink_to(escaped)
                ignored = sources / "ignored"
                ignored.mkdir()
                (ignored / ".gdignore").touch()
                (ignored / "Hidden.kt").write_text("package test.project\nfun List<String>.p5230IndexedHidden() = size\n")
                workspace = outside / "trusted-workspace"
                sibling = workspace / "sibling-kotlin"
                sibling.mkdir(parents=True)
                unused = workspace / "unused-kotlin"
                unused.mkdir()
                (unused / "Unused.kt").write_text(
                    "package p5244.sibling\nfun String.p5244ExternalUnpublished() = length\n")
                (sibling / "External.kt").write_text("""package p5244.sibling
fun String.p5244ExternalFormat(value: String) = this + value
fun String.p5244ExternalFormat(value: Int) = repeat(value)
val String.p5244ExternalLength get() = length
""")
                refused = outside / "unauthorized"
                refused.mkdir()
                (refused / "Refused.kt").write_text(
                    "package p5244.sibling\nfun String.p5244ExternalEscape() = length\n")
                (sibling / "Escaped.kt").symlink_to(refused / "Refused.kt")
                alias = workspace / "alias-kotlin"
                alias.symlink_to(refused, target_is_directory=True)
                env["GODOT_KOTLIN_COMPLETION_EXTERNAL_PROJECT"] = str(project.resolve())
                env["GODOT_KOTLIN_COMPLETION_EXTERNAL_GRADLE_BASES"] = str(workspace.resolve())
                env.pop("GODOT_KOTLIN_COMPLETION_EXTERNAL_SOURCE_ROOTS", None)
                env["GODOT_KOTLIN_COMPLETION_SOURCE_ROOTS"] = os.pathsep.join(
                    ("p5230-kotlin-sources", "../outside-sources", str(outside)))
            elif mode == "kcompletion":
                env.pop("GODOT_KOTLIN_COMPLETION_HOST", None)
            # K2 indexes project sources in another process. A headless frame count is not
            # a wall-clock deadline for the compiler and can expire while it is still running.
            watchdog = [] if analysis or mode in ("kcompilercompletion", *source_modes) else ["--quit-after", "6000"]
            focus = env.get("GODOT_KOTLIN_EDITOR_PROBE_FOCUS")
            sessions = [] if mode == "kcompilercompletion" and focus == "compiler_context" else [
                (engine, project, env, marker)
            ]
            if mode == "kparameterlookup" and not focus:
                env["GODOT_KOTLIN_EDITOR_PROBE_FOCUS"] = "parameter_declarations"
                named = dict(env, GODOT_KOTLIN_EDITOR_PROBE_FOCUS="named_arguments")
                sessions.append((engine, project, named, marker))
            if mode == "kattachedbarecompletion":
                valid, mismatch = attached_menu_library(scratch, env)
                env["GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS"] = str(valid)
                mismatch_project = scratch / "menu-mismatch"
                prepare_analysis_project(mismatch_project)
                mismatch_env = dict(env, GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS=str(mismatch),
                                    GODOT_KOTLIN_ATTACHED_MENU_MISMATCH="1")
                sessions.append((engine, mismatch_project, mismatch_env, marker))
            if mode in ("kbinaryaliaschain", "kbinaryparameterizedalias"):
                mismatch_project = scratch / "closed-alias-chain-mismatch"
                prepare_analysis_project(mismatch_project)
                manifest = Path(env["GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS"])
                mismatch = wrong_bare_sibling_alias_attachment(scratch, manifest)
                mismatch_env = dict(env, GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS=str(mismatch),
                                    GODOT_KOTLIN_EDITOR_PROBE_FOCUS="mismatch")
                sessions.append((engine, mismatch_project, mismatch_env, marker))
            if mode == "kbinaryreferences":
                mismatch_project = scratch / "bare-alias-mismatch"
                prepare_analysis_project(mismatch_project)
                manifest = Path(env["GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS"])
                mismatch = wrong_bare_sibling_alias_attachment(scratch, manifest)
                mismatch_env = dict(env, GODOT_KOTLIN_EDITOR_PROBE="kbinaryaliasrefusal",
                                    GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS=str(mismatch))
                sessions.append((engine, mismatch_project, mismatch_env, "KOTLIN_BINARY_ALIAS_REFUSAL_RESULT"))
                nested_project = scratch / "nested-alias-mismatch"
                prepare_analysis_project(nested_project)
                nested_env = dict(mismatch_env, GODOT_KOTLIN_EDITOR_PROBE_FOCUS="nested")
                sessions.append((engine, nested_project, nested_env, "KOTLIN_BINARY_ALIAS_REFUSAL_RESULT"))
                closed_project = scratch / "closed-type-alias-mismatch"
                prepare_analysis_project(closed_project)
                closed_env = dict(mismatch_env, GODOT_KOTLIN_EDITOR_PROBE_FOCUS="closed_type")
                sessions.append((engine, closed_project, closed_env, "KOTLIN_BINARY_ALIAS_REFUSAL_RESULT"))
                nullable_project = scratch / "nullable-alias-mismatch"
                prepare_analysis_project(nullable_project)
                nullable_env = dict(mismatch_env, GODOT_KOTLIN_EDITOR_PROBE_FOCUS="nullable")
                sessions.append((engine, nullable_project, nullable_env, "KOTLIN_BINARY_ALIAS_REFUSAL_RESULT"))
                for lower_priority in ("completion", "hover"):
                    priority_project = scratch / (lower_priority + "-navigation-priority")
                    prepare_analysis_project(priority_project)
                    hold_dir = scratch / (lower_priority + "-held-host")
                    wrapper = held_navigation_host(hold_dir, env["GODOT_KOTLIN_COMPLETION_HOST"])
                    priority_env = dict(env, GODOT_KOTLIN_EDITOR_PROBE="knavigationpriority",
                                        GODOT_KOTLIN_COMPLETION_HOST=str(wrapper),
                                        GODOT_KOTLIN_NAVIGATION_PRIORITY_PHASE=lower_priority,
                                        GODOT_KOTLIN_NAVIGATION_PRIORITY_STATE=str(hold_dir / "state"))
                    sessions.append((engine, priority_project, priority_env, "KOTLIN_NAVIGATION_PRIORITY_RESULT"))
                for case, unproven_manifest in unproven_alias_attachments(scratch, manifest):
                    unproven_project = scratch / ("unproven-alias-" + case)
                    prepare_analysis_project(unproven_project)
                    unproven_env = dict(mismatch_env, GODOT_KOTLIN_EDITOR_PROBE_FOCUS="unproven",
                                        GODOT_KOTLIN_ALIAS_PROOF_CASE=case,
                                        GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS=str(unproven_manifest))
                    sessions.append((engine, unproven_project, unproven_env, "KOTLIN_BINARY_ALIAS_REFUSAL_RESULT"))
            if mode == "kbareexpressioncompletion":
                refresh_project = scratch / "indexed-completion-refresh"
                prepare_analysis_project(refresh_project)
                prepare_bare_expression_imports(refresh_project)
                refresh_env = dict(env, GODOT_KOTLIN_EDITOR_PROBE="kindexedcompletionrefresh")
                sessions.append((engine, refresh_project, refresh_env, "KOTLIN_INDEXED_COMPLETION_REFRESH_RESULT"))
                scope_project = scratch / "indexed-completion-scope"
                prepare_analysis_project(scope_project)
                prepare_indexed_completion_scope(scope_project)
                scope_env = dict(env, GODOT_KOTLIN_EDITOR_PROBE="kindexedcompletionscope")
                sessions.append((engine, scope_project, scope_env, "KOTLIN_INDEXED_COMPLETION_SCOPE_RESULT"))
            if (mode == "kcompilercompletion" and not args.skip_compiler_context
                    and focus in (None, "", "compiler_context")):
                # The context families use fresh portable editors and separate buffers. Keep
                # the existing per-session and outer deadlines while requiring every family.
                for group in ("dispatch", "scope", "arguments", "budget"):
                    context_root = scratch / ("context-" + group)
                    context_root.mkdir()
                    (context_root / "_sc_").touch()
                    context_app = context_root / "Godot.app"
                    context_project = context_root / "project"
                    subprocess.run(["cp", "-cR", app, context_app], check=True)
                    subprocess.run(["cp", "-cR", project, context_project], check=True)
                    priority = context_root / "completion-priority"
                    wrapper = held_navigation_host(priority, env["GODOT_KOTLIN_COMPLETION_HOST"])
                    context_env = dict(env, GODOT_KOTLIN_EDITOR_PROBE_FOCUS="compiler_context",
                                       GODOT_KOTLIN_EDITOR_COMPILER_CONTEXT_GROUP=group,
                                       GODOT_KOTLIN_COMPLETION_EXTERNAL_PROJECT=str(context_project.resolve()),
                                       GODOT_KOTLIN_COMPLETION_HOST=str(wrapper),
                                       GODOT_KOTLIN_COMPLETION_HOLD_PREFIX="p5241Hold",
                                       GODOT_KOTLIN_NAVIGATION_PRIORITY_STATE=str(priority / "state"))
                    sessions.append((context_app / "Contents/MacOS/Godot", context_project, context_env,
                                     f"KOTLIN_COMPILER_CONTEXT_{group.upper()}_RESULT"))

            timeout = engine_probe_timeout(mode)

            def run_session(session):
                executable, test_project, environment, terminal = session
                session_started = time.monotonic()
                # Leave CPU time for the compiler and source-receipt workers in the real editor probe.
                frame_cap = ["--max-fps", "60"] if analysis or mode == "kcompilercompletion" or (mode in source_modes and os.environ.get("GITHUB_ACTIONS") == "true") else []
                try:
                    result = subprocess.run(
                        [executable, "--headless", "--editor", "--path", test_project, *frame_cap, *watchdog],
                        capture_output=True, text=True,
                        timeout=timeout,
                        env=environment,
                    )
                    output = result.stdout + result.stderr
                    status = f"[exit {result.returncode}]"
                except subprocess.TimeoutExpired as failure:
                    output = ((failure.stdout or b"") + (failure.stderr or b"")).decode(errors="replace")
                    status = f"[timeout {failure.timeout}s]"
                    result = None
                duration = time.monotonic() - session_started
                return result, output + f"\n{status}\n[session {terminal}: {duration:.1f}s]\n", terminal

            engine_started = time.monotonic()
            # Compiler-backed sessions issue fresh Native K2 requests. Preserve
            # each editor's request deadlines by running the sessions in sequence.
            outcomes = []
            with log.open("w") as report:
                for session in sessions:
                    outcome = run_session(session)
                    outcomes.append(outcome)
                    report.write(outcome[1])
                    report.flush()
                engine_elapsed = time.monotonic() - engine_started
                elapsed = time.monotonic() - started
                report.write(f"\n[engine {engine_elapsed:.1f}s, total {elapsed:.1f}s]\n")
        output = "".join(capture for _, capture, _ in outcomes)
        for result, _, terminal in outcomes:
            if result is None:
                raise RuntimeError(f"{mode} ({terminal}) exceeded its headless deadline; see {log}")
            if result.returncode != 0:
                raise RuntimeError(f"{mode} ({terminal}) exit {result.returncode}; see {log}")
        result = outcomes[0][0]
        if mode in ("kanalysismemberlookup", "kanalysisconstructorlookup", "kanalysisextensionlookup"):
            passed = (marker in result.stdout
                      and output.splitlines().count(ANALYSIS_PROBES[mode][1]) == (5 if mode == "kanalysismemberlookup" else 3))
            if mode == "kanalysisextensionlookup":
                passed = passed and output.splitlines().count("KOTLIN_ANALYSIS_CODEEDIT selected") == 1
        elif mode == "kanalysisinnerconstructor":
            decisions = [line for line in output.splitlines() if line.startswith("KOTLIN_ANALYSIS_CODEEDIT ")]
            passed = (marker in result.stdout
                      and decisions == [ANALYSIS_PROBES[mode][1]] * 5 + ["KOTLIN_ANALYSIS_CODEEDIT declined"] * 2)
        elif mode == "kanalysistypedaliasreference":
            decisions = [line for line in output.splitlines() if line.startswith("KOTLIN_ANALYSIS_CODEEDIT ")]
            passed = (marker in result.stdout
                      and decisions == [ANALYSIS_PROBES[mode][1]] * 6 + ["KOTLIN_ANALYSIS_CODEEDIT declined"] * 2)
        elif mode in ("kanalysisboundextensionreceivers", "kanalysisgroupedboundreceivers"):
            decisions = [line for line in output.splitlines() if line.startswith("KOTLIN_ANALYSIS_CODEEDIT ")]
            passed = (marker in result.stdout
                      and decisions == [ANALYSIS_PROBES[mode][1]] * 4 + ["KOTLIN_ANALYSIS_CODEEDIT declined"] * 3)
        elif mode == "kanalysisreceiverfunctionreference":
            decisions = [line for line in output.splitlines() if line.startswith("KOTLIN_ANALYSIS_CODEEDIT ")]
            passed = (marker in result.stdout
                      and decisions == [ANALYSIS_PROBES[mode][1]] * 7 + ["KOTLIN_ANALYSIS_CODEEDIT declined"] * 3)
        elif mode == "kanalysisrangereference":
            decisions = [line for line in output.splitlines() if line.startswith("KOTLIN_ANALYSIS_CODEEDIT ")]
            passed = (marker in result.stdout
                      and decisions == [ANALYSIS_PROBES[mode][1]] * 4 + ["KOTLIN_ANALYSIS_CODEEDIT declined"] * 4)
        elif mode in ("kanalysisqualifiedargument", "kanalysiscallbackargument", "kanalysisobjectextlookup", "kanalysisboundreceiverlookup", "kanalysisdatacopycallee", "kanalysisdatacopyargument", "kanalysissuspendlookup", "kanalysissuspendreference", "kanalysisgenericreference", "kanalysisinheritedreference", "kanalysisassignmentreference", "kanalysisbranchreference", "kanalysisblockreference", "kanalysislambdareference", "kanalysisreturnreference", "kanalysistrailingreference", "kanalysiselvisreference", "kanalysisdefaultreference", "kanalysislazyreference", "kanalysisgetterreference", "kanalysiswrappeddelegatereference", "kanalysisinfixreference", "kanalysisindexreference", "kanalysiscompoundindexreference", "kanalysisoperatorreference", "kanalysisinvokedreference", "kanalysisexplicitinvokereference", "kanalysisinvokelambdareference", "kanalysisindexedsetreference", "kanalysisdelegatedconstructorreference", "kanalysiscontainsreference", "kanalysiscomparisonreference", "kanalysiscompoundassignreference"):
            decisions = [line for line in output.splitlines() if line.startswith("KOTLIN_ANALYSIS_CODEEDIT ")]
            passed = (marker in result.stdout
                      and decisions == [ANALYSIS_PROBES[mode][1]] * 4 + ["KOTLIN_ANALYSIS_CODEEDIT declined"] * 2)
        elif mode in ("kanalysismemberinvoke", "kanalysisimplicitextensionproperty", "kanalysislexicalmember", "kanalysisunboundmemberref", "kanalysisboundmemberref", "kanalysisqualifiedmemberref"):
            decisions = [line for line in output.splitlines() if line.startswith("KOTLIN_ANALYSIS_CODEEDIT ")]
            passed = (marker in result.stdout
                      and decisions == [ANALYSIS_PROBES[mode][1]] * 3 + ["KOTLIN_ANALYSIS_CODEEDIT declined"] * 2)
        elif mode == "kanalysisimplicitextension":
            decisions = [line for line in output.splitlines() if line.startswith("KOTLIN_ANALYSIS_CODEEDIT ")]
            passed = (marker in result.stdout
                      and decisions == [ANALYSIS_PROBES[mode][1]] * 2 + ["KOTLIN_ANALYSIS_CODEEDIT declined"] * 2)
        elif mode in ("kanalysisindexargument", "kanalysislocalreadargument", "kanalysisstringtemplateargument", "kanalysisexplicitreadargument", "kanalysiselvisargument", "kanalysiscallreceiver"):
            decisions = [line for line in output.splitlines() if line.startswith("KOTLIN_ANALYSIS_CODEEDIT ")]
            passed = (marker in result.stdout
                      and decisions == [ANALYSIS_PROBES[mode][1]] * 4 + ["KOTLIN_ANALYSIS_CODEEDIT declined"] * 2)
        elif mode in ("kanalysissafeargument", "kanalysisreadargument", "kanalysissmartcastargument", "kanalysissamebuffercall"):
            decisions = [line for line in output.splitlines() if line.startswith("KOTLIN_ANALYSIS_CODEEDIT ")]
            passed = (marker in result.stdout
                      and decisions == [ANALYSIS_PROBES[mode][1]] * 3 + ["KOTLIN_ANALYSIS_CODEEDIT declined"] * 2)
        elif mode in ("kanalysisconditionalcall", "kanalysisbranchargument"):
            decisions = [line for line in output.splitlines() if line.startswith("KOTLIN_ANALYSIS_CODEEDIT ")]
            passed = (marker in result.stdout
                      and decisions == [ANALYSIS_PROBES[mode][1]] * 5 + ["KOTLIN_ANALYSIS_CODEEDIT declined"] * 3)
        elif mode == "kanalysiscontextlookup":
            passed = marker in result.stdout and output.splitlines().count(ANALYSIS_PROBES[mode][1]) == 5
        elif mode == "kanalysiscontextcall":
            passed = marker in result.stdout and output.splitlines().count(ANALYSIS_PROBES[mode][1]) == 5
        elif mode == "kanalysisexplicittypelookup":
            passed = marker in result.stdout and output.splitlines().count(ANALYSIS_PROBES[mode][1]) == 5
        elif mode == "kanalysisfunctionvaluelookup":
            decisions = [line for line in output.splitlines() if line.startswith("KOTLIN_ANALYSIS_CODEEDIT ")]
            selected = ANALYSIS_PROBES[mode][1]
            named_invoke = "KOTLIN_IMPLICIT_INVOKE_ARGUMENT_LOOKUP number=true text=true binding=true refused=true"
            passed = (marker in result.stdout and named_invoke in result.stdout
                      and decisions == [selected, selected, selected + " indexed"] + ["KOTLIN_ANALYSIS_CODEEDIT declined"] * 7)
        elif mode == "kanalysisnamedargumentlookup":
            decisions = [line for line in output.splitlines() if line.startswith("KOTLIN_ANALYSIS_CODEEDIT ")]
            passed = (marker in result.stdout
                      and decisions == [ANALYSIS_PROBES[mode][1]] * 4 + ["KOTLIN_ANALYSIS_CODEEDIT declined"] * 2)
        elif mode == "kanalysisextensionreference":
            decisions = [line for line in output.splitlines() if line.startswith("KOTLIN_ANALYSIS_CODEEDIT ")]
            passed = (marker in result.stdout
                      and decisions == [ANALYSIS_PROBES[mode][1]] * 4 + ["KOTLIN_ANALYSIS_CODEEDIT declined"] * 3)
        elif mode == "kanalysiscallablereference":
            contextual = ("KOTLIN_ANALYSIS_CALLABLE_CONTEXT expression_body=true block_return=true argument=true "
                          "named=true constructor=true refused=true")
            passed = (marker in result.stdout and contextual in result.stdout.splitlines()
                      and output.splitlines().count(ANALYSIS_PROBES[mode][1]) == 12)
        elif mode == "kanalysisextensionpropertylookup":
            passed = (marker in result.stdout
                      and output.splitlines().count(ANALYSIS_PROBES[mode][1]) == 4
                      and output.splitlines().count("KOTLIN_ANALYSIS_CODEEDIT selected") == 1)
        elif analysis:
            terminal = ("KOTLIN_ANALYSIS_CODEEDIT_RESULT local_jump=true nonlocal_jump=true "
                        "ambiguous_unchanged=true disk_unchanged=true" if mode == "kanalysislookup" else
                        "KOTLIN_ANALYSIS_CROSS_LOOKUP overlay=true revised_overlay=true indexed=true "
                        "stale_refused=true ambiguous_refused=true disk_unchanged=true")
            passed = (terminal in result.stdout and marker in result.stdout
                      and ANALYSIS_PROBES[mode][1] in output.splitlines())
        else:
            passed = all(result.stdout.splitlines().count(f"{session_marker} failures=0") == 1
                         for result, _, session_marker in outcomes)
        if not passed:
            raise RuntimeError(f"{mode} failed; see {log}")
        if analysis or mode in ("kcompletion", "kcompilercompletion", *source_modes):
            unexpected = [
                line for line in output.splitlines()
                if "ERROR:" in line or "Leaked instance" in line or "leaked at exit" in line
                or ("[godot-kotlin] save " in line and not line.endswith(" result=0"))
            ]
            if unexpected:
                raise RuntimeError(f"{mode} reported errors after navigation: {unexpected[0]}; see {log}")
        return mode

    with ExitStack() as resources:
        helper_env = {}
        if args.prepare_analysis_helper and any(probe[0] in ANALYSIS_PROBES for probe in probes):
            prepared = Path(resources.enter_context(tempfile.TemporaryDirectory(prefix="godot-analysis-helper-")))
            _, environment = compiler_toolchain(os.environ)
            runner = ROOT / "binding/compiler-tools/analysis-probe/lookup.py"
            setup = subprocess.run([sys.executable, "-B", runner, "--prepare-helper",
                                    args.analysis_api_dir.resolve(), environment["JAVA_HOME"], prepared],
                                   capture_output=True, text=True, env=environment, timeout=45)
            log = (args.analysis_log_dir or ROOT / "logs/development") / "analysis-helper-prepare.log"
            log.write_text(setup.stdout + setup.stderr + f"\n[exit {setup.returncode}]\n")
            sha = setup.stdout.strip()
            if setup.returncode or not re.fullmatch(r"[0-9a-f]{64}", sha):
                raise RuntimeError(f"Analysis API helper preparation failed; see {log}")
            helper_env = {"GODOT_KOTLIN_COMPLETION_ANALYSIS_HELPER": str(prepared / "analysis-helper.jar"),
                          "GODOT_KOTLIN_COMPLETION_ANALYSIS_HELPER_SHA256": sha}
        for analysis, group in groupby(probes, key=lambda probe: probe[0] in ANALYSIS_PROBES):
            if analysis and args.analysis_jobs > 1:
                # Projects, opener files and logs are per probe. Sessions within a
                # probe and the follow-up navigation groups retain their serial order.
                workers = ThreadPoolExecutor(max_workers=args.analysis_jobs)
                try:
                    for mode in workers.map(lambda probe: run_probe(probe, helper_env), group):
                        print(f"{mode}: passed")
                finally:
                    workers.shutdown(cancel_futures=True)
            else:
                for probe in group:
                    print(f"{run_probe(probe, helper_env)}: passed")

    if args.analysis_api_dir is not None and args.only is None and not args.analysis_case:
        member_property_env = dict(os.environ,
                                   GODOT_KOTLIN_COMPLETION_ANALYSIS_API_DIR=str(args.analysis_api_dir.resolve()))
        # This group runs four editors serially. Allow each editor's 90-second subprocess
        # limit plus fixture setup and teardown for the group.
        subprocess.run([sys.executable, ROOT / "parity/editor_async_navigation.py",
                        "--case", "member-property-lookup", "--case", "member-property-this-lookup",
                        "--case", "member-property-chain-lookup", "--case", "member-property-super-lookup",
                        "--log-dir", ROOT / "logs/development/editor-member-property-navigation"],
                       check=True, env=member_property_env, timeout=1600)
        subprocess.run([sys.executable, ROOT / "parity/editor_async_navigation.py",
                        "--case", "member-property-object-lookup",
                        "--log-dir", ROOT / "logs/development/editor-member-property-object-navigation"],
                       check=True, env=member_property_env, timeout=420)
        subprocess.run([sys.executable, ROOT / "parity/editor_async_navigation.py",
                        "--case", "member-property-mutation-lookup",
                        "--log-dir", ROOT / "logs/development/editor-member-property-mutation-navigation"],
                       check=True, env=member_property_env, timeout=420)

        subprocess.run([sys.executable, ROOT / "parity/editor_async_navigation.py",
                        "--case", "extension-property-lookup",
                        "--log-dir", ROOT / "logs/development/editor-extension-property-navigation"],
                       check=True, env=member_property_env, timeout=420)

        subprocess.run([sys.executable, ROOT / "parity/editor_async_navigation.py",
                        "--case", "member-call-receiver-lookup",
                        "--log-dir", ROOT / "logs/development/editor-member-call-receiver-navigation"],
                       check=True, env=member_property_env, timeout=520)


if __name__ == "__main__":
    main()
