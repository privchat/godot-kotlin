import importlib.util
import json
from pathlib import Path
import sys
import tempfile

repo = Path(sys.argv[1]).resolve()
spec = importlib.util.spec_from_file_location("host", repo / "binding/compiler-tools/editor-completion/host.py")
host = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = host
spec.loader.exec_module(host)

with tempfile.TemporaryDirectory() as temp:
    work = Path(temp).resolve()
    project = work / "project"
    project.mkdir()
    build = work / "build"
    build.mkdir()
    discovery = build / "compiler-tools/gradle-dependencies"
    definitions = project / "settings.gradle.kts"
    roots_file = project / host.GRADLE_ROOTS
    roots_file.parent.mkdir()

    def check(label, expected, configured=None):
        roots = host.gradle_root_model(project)
        model = host.gradle_attachment_manifest(build, project, roots)
        actual = host.default_collection_scope_complete(project, roots, configured, build, model)
        print(f"{label}: proven={actual} expected={expected}")
        assert actual is expected

    check("standalone", True)
    check("configured_library", False, str(work / "library.json"))
    definitions.write_text('rootProject.name = "editor"\n')
    check("gradle_project_not_published", False)
    definitions.unlink()
    discovery.mkdir(parents=True)
    check("unpublished_attachment_directory", False)
    discovery.rmdir()

    roots_file.write_text("bad manifest\n")
    check("invalid_source_model", False)
    roots_file.write_text("godot-kotlin-source-roots-v1\nCOMPILATION\tmain\nscripts\nINDEX\tpartial\n")
    check("explicit_incomplete_source_model", False)
    roots_file.write_text("godot-kotlin-source-roots-v1\nCOMPILATION\tmain\nscripts\n")
    check("explicit_source_model_without_binary_receipt", False)
    roots = host.gradle_root_model(project)
    manifest = dict(version=1, project=str(project), complete=True, libraries=[],
                    compilation=roots.compilation, roots_sha256=roots.digest)
    discovery.mkdir()

    def publish(label, expected, **changes):
        (discovery / "attachments.json").write_text(json.dumps(dict(manifest, **changes)))
        check(label, expected)

    publish("matching_anchored_empty_manifest", True)
    publish("stale_source_model", False, roots_sha256="0" * 64)
    publish("different_compilation", False, compilation="test")
    publish("incomplete_discovered_manifest", False, complete=False)
    publish("binary_in_complete_manifest", False, libraries=[{"id": "example"}])
    publish("unrelated_discovered_manifest", False, project=str(work / "other-project"))
    legacy = {key: value for key, value in manifest.items() if key not in ("roots_sha256", "compilation")}
    (discovery / "attachments.json").write_text(json.dumps(legacy))
    check("unanchored_legacy_manifest", False)

with tempfile.TemporaryDirectory() as temp:
    work = Path(temp).resolve()
    project = work / "project"
    (project / "scripts").mkdir(parents=True)
    source = work / "buffer.kt"
    source.write_text("package example\nval ref: () -> Int = ::answer\n")
    answer = work / "answer.txt"
    offset = source.read_text().index("answer")
    args = [str(repo / "host.py"), str(source), str(answer), str(project), f"--lookup={offset}:{offset + 6}"]
    events = []

    def model_stub(*_):
        events.append("attachment_model")
        return {}

    def sources_stub(*_, **kwargs):
        events.append("source_proof")
        kwargs["scope_proof"].append("scope")
        if validate_scope:
            proof = kwargs["default_collection_scope"]
            assert proof() and proof()
        return {}, False, accepted

    def load_stub(*_):
        events.append("attach")
        return {}, "receipt"

    def infer_stub(*_, **_ignored):
        events.append("infer")
        return ""

    host.gradle_attachment_manifest = model_stub
    host.project_sources = sources_stub
    host.load_attachments = load_stub
    host.infer = infer_stub
    for label, validate_scope, accepted, expected in (
        ("refused_before_attachments", False, False, ["source_proof"]),
        ("ordinary_accepted_lookup", False, True, ["source_proof", "attachment_model", "attach", "infer"]),
        ("new_scope_reuses_single_model_snapshot", True, True, ["source_proof", "attachment_model", "attach", "infer"]),
    ):
        events.clear()
        sys.argv = args
        host.main()
        print(f"{label}: {' -> '.join(events)}")
        assert events == expected
