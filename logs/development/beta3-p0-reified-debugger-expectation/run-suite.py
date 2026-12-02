from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd()))
import dev

root = Path(sys.argv[1]).resolve()
dev.PROJECT = root / "project" if sys.argv[3] == "before" else dev.ROOT / "test-project"
dev.SCRIPT_COPIES = dev.PROJECT / "scripts"
dev.ENGINE = Path(sys.argv[2]).resolve()
dev.LOGS = root / (sys.argv[3] + "-logs")
dev.verify_debugger_break()
