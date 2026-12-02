# Preserve an active unsaved text reader during targeted Git refresh

The official Godot 4.8 beta3 editor used a real linked Git worktree with an active native text tab containing an unsaved draft. The baseline refused. The candidate applied the reviewed Git change to the pristine JSON, Kotlin or C# tabs and restored the same active reader. The probes traversed its dirty undo and redo branches and checked the caret, saved version and on-disk bytes. A late buffer edit and a late disk write each caused refusal before any Git publication.

The candidate keeps the existing compiled Kotlin digest and .NET assembly guards. In the signed .NET test the original managed instance, assembly epoch and assembly SHA-256 were preserved. Affected tabs with editing history, unverified script resources, and open scenes that require external script refresh retain their existing refusal conditions.

An independent upstream experiment found that reopening JSON tabs could discard an unsaved Kotlin source override in an unrelated external-editor scene. The same loss occurred with a full filesystem scan, a per-file update and no explicit notification. Those experiments are archived as failed candidates, and the original scene guard stays in the production patch. The pinned editor exposes no callable setter or scoped reload on the native TextFile tested here. Those methods were unnecessary for preserving a separate reader's existing widget. [Pinned text editor source](https://raw.githubusercontent.com/godotengine/godot/c51ff06e8/editor/script/text_editor.cpp)

[Manifest](manifest.json) records actual exits, observations and commands. [Raw archive](raw.zip) contains the original output.
