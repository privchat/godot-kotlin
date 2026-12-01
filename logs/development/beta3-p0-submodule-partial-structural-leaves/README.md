# Restore an absent leaf of a recorded structural directory

The official beta3 editor's **Project > Tools > Recover Missing Submodule Target/Original File** action can now create one recorded missing file in an existing destination directory created by a file/directory change. The mixed stage-zero index, HEAD, refs, receipt and unmodified siblings stay in place. Recovery binds the existing parent directories by identity and uses exclusive publication. The directory action continues to require a wholly absent directory.

Baseline and candidate use the same native extension and the same editor fixture. Forward and reverse each restore an absent leaf. Late occupation, late parent replacement, edited siblings and unavailable parents each refuse. The structural regression separately checks the nine existing whole-slot cases. See `result.json` for commands, input digests and real exit codes. The accompanying logs retain the tool and editor outcome markers from each invocation.

Remaining boundaries include unchecked ancestors, other structural slots still at their alternate shape, nested replacement roots, and cross-repository atomic recovery.
