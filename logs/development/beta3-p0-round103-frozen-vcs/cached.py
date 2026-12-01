from pathlib import Path
import json, sys, tempfile
sys.path.insert(0, str(Path.cwd()))
from parity.editor_vcs import verify_cached_submodule_checkout
with tempfile.TemporaryDirectory(prefix="cached-vcs-focused-") as d:
    result=verify_cached_submodule_checkout(Path(sys.argv[1]), Path(d), Path(sys.argv[2]),
        cases=("cache-alias", "cached-unicode-tree-alias", "exact-empty"))
print(json.dumps(result, ensure_ascii=False))
