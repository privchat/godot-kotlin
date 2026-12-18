from pathlib import Path
from zipfile import ZipFile

if not __debug__:
    raise RuntimeError("Assertions required")
with ZipFile(Path(__file__).with_name("logs.zip")) as z:
    def read(name, language, code=0):
        text = z.read(name + ".log").decode()
        mono = "mono." if language == "csharp" else ""
        assert f"4.8.stable.{mono}official.6b1d9928d" in text
        assert text.rstrip().endswith(f"[exit {code}]")
        assert not any(t in text for t in ("ERROR:", "WARNING:", "FAIL ", "leaked"))
        return text

    for sender in ("kotlin", "csharp"):
        assert "RESULT save failures=0" in read(sender, sender)
        assert z.read(sender + ".scn").startswith(b"RSRC")
        for target in ("kotlin", "csharp"):
            name = sender + "-" + target
            for suffix in ("", "-binary"):
                text = read(name + suffix, target)
                assert "RESULT load failures=0" in text
                assert [s for s in text.splitlines() if s.startswith("TRANSFER ")] == [
                    f"TRANSFER {i} released=15" for i in range(3)]
                assert [s for s in text.splitlines() if s.startswith("LINKS ")] == [
                    f"LINKS loaded=true persistent={i} total={i + int(target == 'csharp')}" for i in (4, 2, 0)] * 3
                if target == "kotlin":
                    assert "instance_create=45 " in text and "instance_free=45 " in text
                if suffix and sender != target:
                    for member in ("kotlin_pinged", "kotlin_on_ping"):
                        assert f"META {member} name=amount hint=0" in text
                print(name + suffix, "3 rounds, 45 released")
            if sender != target:
                for suffix, reason in (("-partial", "dependencies"), ("-wrong", "signature")):
                    text = read(name + suffix, target, 1)
                    assert "REFUSED " + reason in text and "TRANSFER " not in text and "LINKS " not in text
