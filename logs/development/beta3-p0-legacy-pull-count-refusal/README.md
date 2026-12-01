# P0-06 · Report the ordinary Linked Git Pull file-count limit before inspecting the index

The ordinary Verify and Apply Linked Git Files action reads the bounded diff of its pinned commits before inspecting the checkout index. It refuses a change set outside the 1–64 file range. The index rules and index output limit remain unchanged for eligible change sets. Expanded and Larger keep their existing order and limits.

The frozen beta3 suite failed the existing 128-change ordinary-menu refusal case because the first `ls-files -v -z` query returned 17,027 bytes above its 16,384-byte limit. An instrumented stock copy displays the exact command, subprocess status and byte count. The candidate uses the uninstrumented recovery module. It passes the same real editor Tools fixture with the expected refusal wording and no pending journal, lock, file, index or ref changes. It also correctly refuses 65 root changes and applies 64 ordinary root replacements.

```bash
python3 parity/editor_vcs_linked_file.py --case expanded-legacy-limit --case over-limit --case full-root-set
```
