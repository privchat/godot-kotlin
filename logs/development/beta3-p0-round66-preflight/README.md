# beta3 acceptance input preflight

`python3 ci.py --preflight-only --tools <archives> --engine-source <Godot source> --mono-archive <official beta3 Mono ZIP> --analysis-api-dir <pinned jars>` exited 0. It checked the pinned engine commit, archive digests, and ten Analysis API jars. This lane does not build, launch Godot, run the unified suite, or produce an export.
