# Linked worktree Pull recovery

The macOS recovery command inspects a versioned journal using local Git, the registered linked worktree, and the journal's physical file identities. It verifies the fast-forward's recorded existing regular root files and compares each recorded pair of digests with Git's committed blobs.

```sh
python3 linked_pull_recovery.py /absolute/path/to/linked-worktree
python3 linked_pull_recovery.py /absolute/path/to/linked-worktree --slot completed
python3 linked_pull_recovery.py /absolute/path/to/linked-worktree --slot completed --copy-directory /absolute/private-directory
```

Use a physically canonical path for the linked worktree. To export an archived copy, create a private directory with mode `0700` outside any Git repository. The command creates `godot-kotlin-retained-file.bin` without replacing an existing file and reports its SHA-256. The file is available for manual comparison with the live asset. If an editor wrote to the archived inode through a descriptor it opened before Pull, the command preserves those bytes and reports `retained_bytes_changed`.

| State | Meaning |
| --- | --- |
| `none` | The selected journal slot has no published journal. |
| `pending` | The linked branch still points to the original commit and the file/index slots follow the recorded exchange order. Once a file or index has been exchanged, the journal must still own its exact Git index lock. |
| `published` | The branch points to the incoming commit and the published file and index match the journal. The original inode is still available. |
| `rolled-back` | The branch, original file and original index match the recorded pre-Pull state. The archive retains the incoming inode. |
| `foreign` | A file, index, lock, or exchange position differs from a recoverable state. Copy-out is possible only if the archived original inode still matches. |
| `busy` | A process holds the journal's owner lock. Inspect again once it has finished. |
| `refused` | The tool could not establish the linked repository, journal, branch, file or copy destination identity. |

This command uses a shared owner lock and leaves the checkout, journal, Git index, Git refs, and Git locks intact. The official editor currently supports same-tree linked Pull. The command below provides a bounded CLI transaction writer. Wider changed-tree Pull and native dock integration remain open. The parity fixture creates journals in disposable repositories and confirms recovery observations and copy-out after real process interruption.

```sh
python3 parity/linked_pull_recovery.py
```

## Copy from a sealed terminal journal after Git moves on

After a later commit, branch switch, or fetch, the live `--slot` check may refuse because the recorded refs have changed. Use `--sealed-slot completed` to read the original file retained by a completed Pull or `--sealed-slot rolled-back` to read the incoming file retained by a rollback.

```sh
python3 linked_pull_recovery.py /absolute/path/to/linked-worktree --sealed-slot completed
python3 linked_pull_recovery.py /absolute/path/to/linked-worktree --sealed-slot completed \
  --copy-directory /absolute/private-directory
```

For a multi-file slot, add `--file EXACT_RECORDED_NAME` when copying. The report lists the retained files and marks files changed through an older editor descriptor. The command verifies the recorded settlement, Git commit pair or archived proof, and retained inodes, then copies outside Git without overwriting the destination. A pending or unsealed journal still requires live inspection. An independent Git index lock can stay in place. The recovery owner lock still prevents reading during an active recovery transaction.

To copy every file from a verified multi-file slot in one operation, use:

```sh
python3 linked_pull_recovery.py /absolute/path/to/linked-worktree --sealed-slot completed \
  --bundle --copy-directory /absolute/private-directory
```

The ZIP preserves recorded filenames and file modes and reports the checksum and late-write status of each retained file. The command rechecks each file before writing and refuses an existing ZIP or a destination in a Git checkout. Both terminal slots support this operation.

Select **Retained Git index** in the editor's archive export dialog or add `--copy-index` to a command using `--sealed-slot` or an exact `--archive` ID. The tool verifies the archived inode and exports its raw bytes and checksum to `godot-kotlin-retained-index.bin` without overwriting an existing file. The copy leaves the current index in place. The retained index is the original index for a completed Pull and the displaced incoming index for a rollback.

Retire a settled archive when you want to reuse the terminal slot or keep its proof for recovery after Git object pruning.

## Inspect recovery in the editor

In an editor with the linked Pull tools configured, choose **Project > Tools > Inspect Linked Git Pull Recovery**. Select pending status, verified parked originals, a completed or rolled-back archive, or archive history. To inspect a historical record, enter the exact archive ID displayed by the history view. The Git Diff panel shows the verified report, including late writes to retained files when present. The view works without write grants and leaves the index, refs, buffers and journals in place.

After inspecting a completed, rolled-back or exact historical archive, choose **Project > Tools > Export Inspected Linked Pull Archive**. Select a retained file, or the ZIP option when the archive contains multiple files or a nested path. Enter the absolute path of an existing private directory outside Git, then confirm. The tool copies the currently verified retained bytes, including late writes. It checks the exact archive ID again, refuses a changed sealed slot or existing output file, and shows the output path and SHA-256. Pending journals still use the separate recovery commands below.

With the corresponding path grants and linked_pull_retire.py installed alongside the trusted tools, choose **Project > Tools > Move Settled Linked Pull to History** after inspecting the active completed or rolled-back record. The tool checks the same archive and commit IDs before opening confirmation and again on confirmation. The entire archive moves into recovery history, where it remains available for inspection or export. A new Pull can then use the released slot. This action accepts only settled records. Resume or roll back pending work first.

To resume or roll back an unpublished interruption, inspect **Pending status**, then choose **Project > Tools > Recover Inspected Pending Pull**. Select rollback or resume and confirm the displayed commits. Keep linked_pull_rollback.py alongside the trusted tools for rollback. Both actions require the exact write and switch path grants. They verify the inspected journal ID while its owner lock is held and refuse changed files, index, refs or opened affected tabs. The result becomes a sealed archive. Published or foreign journals use the separate recovery commands below.

## Preflight a group of local submodule updates

With the Kotlin Git diff addon enabled, choose **Project > Tools > Preflight Local Git Submodule Updates**. Enter one project-relative path per line and select **Preflight**. The Git Diff panel lists the selected paths and reports whether the whole group is ready on the current local state. Opening the dialog again starts with an empty input. [Editor menu evidence](../logs/development/beta3-p0-submodule-preflight-menu/result.json)

The native `KotlinGitStatus.preflight_local_submodule_updates(PackedStringArray)` editor method accepts up to 16 explicitly selected leaf checkouts. Each path can name a nested child of an already aligned and verified owner. The method checks every selected checkout and its administration, the exact parent gitlink, clean index and working files, root and selected checkout locks, and the locally present target tree. It requires the same repository and checkout grants as an update. Duplicate paths, ancestor-child pairs, and selected checkouts whose indexes contain Gitlinks are refused.

By default, a missing local target causes refusal. Choose **Include explicitly authorized remote sources** or call `preflight_authorized_submodule_updates(PackedStringArray)` to check an exact bare repository granted through `GODOT_KOTLIN_VCS_FILE_REMOTE_ROOT`. The recorded submodule URL must match that grant. Before accepting a missing target, the method verifies an ordinary advertised branch tip, fast-forward ancestry, safe tree paths and local availability of the target object history in that bare repository. Hidden refs, shallow repositories, alternate object stores and child URL rewrites cause refusal.

Both modes leave files, indexes, refs and object stores in place. Each subsequent update has its own checks. Applying a group as one recoverable transaction remains pending. [Local preflight evidence](../logs/development/beta3-p0-submodule-group-preflight/result.json) · [Authorized-source evidence](../logs/development/beta3-p0-submodule-authorized-preflight/result.json)

### Inspect the local update plan

Choose **Project > Tools > Inspect Local Git Submodule Update Plan** to list each selected leaf's current and target commit in the entered order. Inspect the same paths again to see whether the plan changed during this editor session. The plan identifies checkouts already at their target alongside pending leaves.

The native `inspect_local_submodule_update_plan(PackedStringArray)` method returns the ordered rows and the inspected repository snapshots. These include resolved HEAD commits, Git metadata SHA-256 values and checkout and administration directory identities, for selected checkouts and their verified ancestors. Each Git metadata file must be an ordinary file up to 16 MiB. A caller can repeat the inspection and compare both reports. This is a read-only observation of eligible local targets. [Plan and reinspection evidence](../logs/development/beta3-p0-submodule-local-plan/result.json)

### Inspect progress against a saved plan

After inspecting a local submodule update plan, choose **Project > Tools > Check Local Git Submodule Plan Progress** to compare the current checkouts with that plan. The report counts pending leaves that have reached the verified detached target from the start of the selected order. It identifies targets reached out of order and refuses to match the plan when parent state, repository identity or protected metadata changed. A leaf already aligned when the plan was inspected remains outside the pending count.

The comparison reports observed state. A successful inspection replaces the previous plan. Godot saves the plan in the project's ordinary `.godot/editor` metadata on normal shutdown. The editor can restore it on restart and rechecks the current Git state and grants before reporting progress. A saved plan is limited to 16 selected leaves, 128 repositories and 256 KiB. Records for a different project, invalid records and metadata path aliases are refused. Transaction ownership, automatic replay and rollback require a separate journal. [Progress evidence](../logs/development/beta3-p0-submodule-plan-progress/result.json) · [Restart evidence](../logs/development/beta3-p0-submodule-plan-persistence/result.json)

### Apply the next local step

Inspect a local plan in the current editor session and choose **Project > Tools > Apply Next Local Git Submodule Plan Step**. The confirmation names the first pending path and both commits. The addon rechecks the entire group on confirmation. The native writer then verifies the old and target commits, the root commit, the parent index, and the selected checkout's identity and Git metadata before performing the existing non-forcing detached checkout.

The action applies one locally available leaf at a time. It preserves named branches and lets you review progress before confirming another step. A restored plan remains available for progress inspection. The regular apply action starts from a plan inspected in this session. Whole-group transaction ownership and automatic recovery remain pending. [Confirmed step evidence](../logs/development/beta3-p0-submodule-plan-apply/result.json)

### Resume a saved local plan

After a normal editor restart, choose **Project > Tools > Resume Saved Local Git Submodule Plan**. The editor checks the current grants, parent and checkout state, and saved order. If at least one initially pending leaf has reached its target in order, the confirmation displays the next path and both commits. Confirm it to perform that one local checkout. The same full-plan and native checks run again before writing.

A saved plan with no observed progress requires a fresh inspection to start. Groups with out-of-order progress or changed protected state require review before continuing. The saved record describes observed state and carries no transaction ownership. [Restart and resume evidence](../logs/development/beta3-p0-submodule-plan-resume/result.json)

### Record a submodule step before checkout

Install `submodule_step_receipt.py` beside the trusted linked Pull tools and configure their existing Python and tool paths. After a fresh local plan inspection, choose **Project > Tools > Apply Next Submodule Step with Recovery Record**. The confirmed action publishes and flushes a content-addressed witness under `.git/kotlin-submodule-step-receipts` before it invokes the existing single-step writer. It rechecks the live plan after publication. If the record cannot be stored, the checkout does not start.

Choose **Inspect Latest Submodule Step Recovery Record** to compare the most recent validly named record with the current Git state. The Git Diff panel distinguishes the exact state before the step, the verified selected target, and a state that no longer matches. Records are limited to 32 KiB in an owned private directory with at most 64 entries. The inspection is read-only and requires live checks to describe current progress. The record identifies an observed state and carries no transaction ownership. [Interrupted-process evidence](../logs/development/beta3-p0-submodule-step-receipt/result.json)

### Retry a recorded step

If inspection still matches the exact pre-checkout state, choose **Project > Tools > Retry Recorded Local Submodule Step**. Review the receipt ID, selected path and both commits. Confirm to apply that same local step once. The editor reopens the latest receipt and checks the entire live plan again at confirmation. A completed step reports its existing target. A different plan, a changed receipt, missing grants or a changed checkout requires a new inspection.

The retry uses the existing non-forcing checkout and leaves the receipt available for another read-only inspection. [Retry evidence](../logs/development/beta3-p0-submodule-step-retry/result.json)

### Preflight a group from a pinned loopback Git daemon

In the submodule group preflight dialog, enable **Include explicitly authorized remote sources**. For a missing target, the tool accepts a numeric loopback Git-daemon URL on `127.0.0.1` or `::1`, with an explicit port. Each affected parent's configured submodule URL must equal the exact `GODOT_KOTLIN_VCS_GIT_REMOTE_URL` grant. Set `GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_BRANCH` to the branch name and `GODOT_KOTLIN_VCS_LINKED_GIT_REMOTE_COMMIT` to the full target object ID. The branch advertisement and selected Gitlink must agree with the pinned commit.

Git downloads the exact advertised commit into a private temporary bare repository. The probe checks ancestry, change types, path uniqueness and tree completeness, then removes the temporary repository. The selected checkouts, refs, indexes and object stores stay in place. For different missing targets, keep the same exact URL and use `GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_TARGETS` instead of the single-branch and commit grants. Enter up to 16 rows, each containing a simple branch name, a tab and its full lowercase commit ID. Branch names and commit IDs must be unique. Each missing Gitlink must have its own matching advertised branch tip. To use more than one exact loopback URL, use `GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_SOURCES` by itself. Enter up to 16 rows with an exact URL, simple branch name and full lowercase commit ID separated by tabs. A URL cannot repeat a branch or commit. The configured submodule URL and its indexed Gitlink must match the same row. Publishing remote objects from this preflight remains open. [Beta3 multiple-endpoint evidence](../logs/development/beta3-p0-submodule-network-sources/result.json) [Beta3 multiple-target evidence](../logs/development/beta3-p0-submodule-network-targets/result.json) [Beta3 loopback group preflight evidence](../logs/development/beta3-p0-submodule-network-preflight/result.json)

### Preflight a group from separately authorized private IPv4 Git daemons

Set `GODOT_KOTLIN_VCS_SUBMODULE_PRIVATE_GIT_REMOTE_URLS` to a newline-separated list of unique, exact `git://` endpoints in the RFC 1918 IPv4 ranges. Use a canonical numeric address, explicit port and exact repository path. Enter each endpoint's branch and full object ID separately in `GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_SOURCES`, without legacy single-URL grants. A group can mix these endpoints with the existing loopback sources. Git daemon has no host authentication, so the command verifies the separately pinned advertisement, ancestry and complete tree in its private repository. It cannot publish objects to the worktree or remote. The official editor fixture serves read-only stock Git on the same Mac's explicitly chosen private interface and refuses traffic from other addresses. Cross-host, public and non-loopback IPv6 routes are outside this private IPv4 acceptance. [Beta3 private IPv4 daemon evidence](../logs/development/beta3-p0-submodule-private-git-daemons/manifest.json)

### Preflight from a pinned HTTPS Git source

For a single HTTPS endpoint in the exact URL, branch and commit table, use the existing endpoint grant. Its URL must independently match `GODOT_KOTLIN_VCS_HTTPS_REMOTE_URL`. Use the existing `GODOT_KOTLIN_VCS_HTTPS_CA_FILE` and endpoint-scoped `GODOT_KOTLIN_VCS_HTTPS_HELPER` when the endpoint requires them. TLS certificate validation stays enabled and redirects are refused. This probe uses direct HTTPS and supports groups with multiple pinned branches on the same HTTPS endpoint or a mix of that endpoint and authorized loopback Git-daemon sources. It verifies the objects in an isolated temporary repository without changing the working checkouts or their object stores. [Beta3 HTTPS group preflight](../logs/development/beta3-p0-submodule-network-https/result.json)

If a launcher splits environment values at line breaks, use the literal prefix `b64:` followed by canonical padded Base64 of the entire UTF-8 value on one line. This option applies to `GODOT_KOTLIN_VCS_SHOW_UNTRACKED_FILES`, `GODOT_KOTLIN_VCS_FILE_REMOTE_ROOT` and the `GODOT_KOTLIN_VCS_SUBMODULE_` tables ending in `GIT_REMOTE_SOURCES`, `GIT_REMOTE_TARGETS`, `PRIVATE_GIT_REMOTE_URLS`, `HTTPS_REMOTE_URLS` or `SSH_REMOTE_URLS`. The encoded payload is limited to 49,152 characters. Malformed data, embedded NULs and invalid UTF-8 are rejected. Decoded values must pass the same path, endpoint and pin checks as plain text. Base64 provides no confidentiality.

For multiple HTTPS endpoints, set `GODOT_KOTLIN_VCS_SUBMODULE_HTTPS_REMOTE_URLS` alongside the URL, branch and commit table. Use one unique, exact URL per line. An optional tab and absolute path grants that endpoint its own credential helper. Leave the single-endpoint URL and helper unset. The endpoints can use a shared CA bundle via `GODOT_KOTLIN_VCS_HTTPS_CA_FILE`. TLS verification remains mandatory, redirects cause refusal, and each branch advertisement must match its pinned commit at the declared endpoint. Only an isolated temporary object store receives the objects. [Beta3 distinct HTTPS authorities](../logs/development/beta3-p0-submodule-multiple-https/manifest.json)

A third tab-separated field can grant an anonymous HTTP CONNECT proxy for that exact HTTPS endpoint. Use `http://127.0.0.1:PORT` or `http://[::1]:PORT` with an explicit nonzero port. Leave the second field empty when the origin needs no helper. A two-field row still uses a direct connection. Leave global proxy and proxy credential settings unset. Each origin still requires its own TLS validation and exact branch pin. The probe does not fall back to a direct connection when the granted proxy fails. [Beta3 per-endpoint HTTP proxy evidence](../logs/development/beta3-p0-submodule-multiple-https-proxies/manifest.json)

The third field also accepts anonymous `socks5://` and `socks5h://` proxies with an exact numeric loopback address and explicit port. With `socks5://`, the client supplies the resolved address. With `socks5h://`, the authorized origin hostname is resolved by that endpoint's selected proxy. A refused SOCKS route does not fall back to direct DNS or a direct HTTPS connection. Origin TLS and credential scope are unchanged. Non-loopback proxy peers and other schemes still require a separate profile. [Beta3 per-endpoint SOCKS evidence](../logs/development/beta3-p0-submodule-multiple-https-socks/manifest.json)

A fourth tab-separated field can select the origin's CA file for that endpoint. Leave the helper or proxy fields empty when unused. A scoped CA must be a canonical absolute file path and cannot be combined with the shared `GODOT_KOTLIN_VCS_HTTPS_CA_FILE` setting. If a row omits the fourth field while other rows specify it, that row uses platform trust. This keeps independent trust files separate even when their certificates have the same subject. TLS verification still applies through both direct and proxy routes. [Beta3 per-endpoint CA evidence](../logs/development/beta3-p0-submodule-https-scoped-ca/manifest.json)

The proxy field also accepts a TLS CONNECT proxy at the exact numeric loopback address `https://127.0.0.1:PORT` or `https://[::1]:PORT`. For this route, the fifth field must identify that proxy's canonical absolute CA file. The fourth field still applies only to the origin, and may be empty when its trust comes from the shared setting or platform. The proxy and origin must have distinct authorities. The command verifies both TLS connections and sends the origin's scoped authentication only inside its own TLS session. If a proxy refuses the tunnel or fails TLS verification, preflight refuses without a direct retry. [Beta3 per-endpoint TLS proxy evidence](../logs/development/beta3-p0-submodule-https-tls-proxy/manifest.json)

For authenticated TLS CONNECT, the sixth and seventh fields are the proxy username and canonical absolute credential-helper path. The optional eighth field selects `basic` or `digest`. A row without the eighth field uses Basic. The helper is scoped to that exact proxy authority and user. The origin's helper is configured separately. Leave global proxy credentials and authentication settings unset. Incomplete credentials and credentials attached to a plain HTTP route are refused. Digest uses only Digest, even if the proxy offers Basic. [Beta3 scoped TLS proxy authentication evidence](../logs/development/beta3-p0-submodule-https-tls-proxy-auth/manifest.json)

An authenticated SOCKS row uses the same sixth and seventh credential fields and leaves the fifth field empty. Leave the eighth field absent, as SOCKS uses its own authentication exchange. The proxy must use an exact numeric loopback address or the form `socks5://localhost/absolute/socket` or `socks5h://localhost/absolute/socket`. A Unix socket must be owned by the current user, have a private parent directory and pass the existing ancestor and canonical-path checks. Each helper is scoped to the selected username and proxy authority, including the socket path when present. Authentication failure prevents sending the origin request. [Beta3 authenticated SOCKS evidence](../logs/development/beta3-p0-submodule-https-socks-auth/manifest.json)

### Preflight from pinned SSH Git sources

Set `GODOT_KOTLIN_VCS_SUBMODULE_SSH_REMOTE_URLS` alongside the same exact URL, branch and commit table. Each row contains one unique `ssh://user@host:port/absolute/path` URL, the absolute path of its known-hosts file, and the absolute path of its private identity file, separated by tabs. Leave the ordinary single-endpoint SSH grant and key settings unset. Use each host's expected key, including the explicit port in known-hosts, and its own identity. SSH verifies the host key strictly and runs with public-key authentication, no ambient SSH configuration or agent, and no forwarding. The group can mix independently pinned SSH, HTTPS and authorized Git-daemon sources. The probe downloads objects only into a private temporary repository, verifies ancestry and exact tree availability, then removes that repository. [Beta3 SSH group evidence](../logs/development/beta3-p0-submodule-pinned-ssh/manifest.json)

### Continue a recorded submodule group after restarting the editor

Start with **Apply Next Submodule Step with Recovery Record** after inspecting a local plan that selects multiple submodules. On reopening the project, choose **Continue Recorded Local Submodule Group**. The tool verifies that the last recorded step completed in order and that the selected plan, parent repositories and pending checkouts still match. Confirm the next leaf. Before Git changes that checkout, the tool saves a new recovery record that includes the previous record's digest.

**Inspect Latest Submodule Step Recovery Record** shows the verified checkpoint history. If the editor exits after saving the next checkpoint but before updating its checkout, use **Retry Recorded Local Submodule Step** for that pending leaf. A changed checkout, changed confirmation plan or broken receipt history refuses the operation. Each step requires its own confirmation. Checkpoints cover up to 16 ordered steps, with no cross-repository atomicity. [Beta3 group continuation evidence](../logs/development/beta3-p0-submodule-group-receipts/result.json)

### Apply a verified local submodule group in one confirmation

Inspect the local Git plan for at least two selected submodules, then choose **Project > Tools > Apply Verified Local Submodule Group**. Confirm the ordered paths and commit pairs. The editor checks that the receipt store can hold all reviewed checkpoints, saves each checkpoint before its checkout, rechecks the full Git plan after every step, and stops on the first unexpected file, checkout, parent repository, or receipt change. The completion dialog reports how many checkouts updated.

After an interruption, choose **Continue Verified Local Submodule Group** and review only the remaining checkouts. Completed steps must still have the verified native checkout transition in their Git reflog. If the editor stopped after saving a checkpoint and before running Git, the editor can reuse that exact checkpoint. Canceling leaves the checkouts and recovery records in place. The operation applies each Git checkout separately. Cross-repository atomicity remains open. [Beta3 group update evidence](../logs/development/beta3-p0-submodule-batch-forward/manifest.json)

### Restore completed group steps in reverse recorded order

Choose **Project > Tools > Restore Previous Recorded Submodule in Group** to restore the most recently completed checkout in a verified group. Confirm the exact checkout and reverse commit pair. The tool skips a later checkpoint whose Git update never started and verifies any later checkout already at its original state. If Git refreshed an index during the restore, the original HEAD and an exact matching reversal in the reflog are required before the tool allows an earlier step. It rechecks the whole observed group at confirmation and invokes the same guarded checkout restoration used for one record.

Repeat this action after each successful restore, including after restarting the editor. Receipts remain available, and each confirmation restores one checkout. A dirty checkout, unexpected reflog, changed receipt or altered repository state blocks progression. [Beta3 reverse group evidence](../logs/development/beta3-p0-submodule-group-rollback/result.json)

Use **Project > Tools > Restore All Verified Recorded Submodules** to review all remaining recorded checkouts together. The dialog lists the exact paths, reverse commit pairs and receipts in order. It checks each original HEAD attachment and native checkout reflog. After confirmation, Git restores each checkout separately in the listed order and stops if a remaining checkout or receipt changes. The action reports how many checkouts it restored. Reopen it after interruption to review the remaining steps based on the same receipts and Git histories. Cross-repository atomic rollback remains open. [Beta3 group confirmation evidence](../logs/development/beta3-p0-submodule-batch-rollback/manifest.json)

### Restore the original checkout for one recorded step

For the latest completed record, choose **Project > Tools > Restore Original Recorded Submodule Checkout**. The editor verifies that exactly the recorded leaf has reached its clean target and that the saved parent and sibling state still match. Confirm the displayed reverse commit pair. The native check requires the exact last checkout transition and the original recorded HEAD digest. If the original checkout was on a named branch, that direct branch must still point at its original commit. Git then returns to that branch or to the original detached commit using a non-forcing switch.

Git restores the original tracked file contents, staged tree and HEAD attachment. Named refs, sibling checkouts and the receipt are preserved. The restore adds a reflog entry and may refresh index stat data. A missing, changed or oversized HEAD reflog, a moved original branch or an edited checkout prevents restoration. Multi-repository rollback and reversal of a partially populated index or working tree remain open. [Single-step rollback evidence](../logs/development/beta3-p0-submodule-step-rollback/result.json)

### Finish an interrupted detached checkout with all target files in place

If a saved submodule step has left the entire target index and worktree in place while detached HEAD still contains the recorded original commit, choose **Project > Tools > Finish Interrupted Detached Submodule Checkout**. Inspect the original and target commits and confirm. The recovery tool checks the latest receipt, the Git-managed checkout registration, the other recorded repositories, and every ordinary tracked file against its incoming Git blob. It locks the existing index and uses a prepared Git ref transaction to advance only the detached HEAD. Git may append a reflog entry. No project file, named branch, or index content is rewritten.

This recovery requires a fully materialized target with up to 128 regular files, 1 MiB per file and 8 MiB total. The tool refuses a mixed or edited worktree, untracked files, an attached HEAD, changed receipts or repository metadata, mismatched indexes, and existing index locks. An incomplete target needs a different recovery path. [Beta3 partial recovery evidence](../logs/development/beta3-p0-submodule-partial-finish/result.json)

### Finish a complete interrupted step in one confirmation

When every target file is already in place and the detached HEAD and non-split index still match the original receipt, select **Project > Tools > Finish Complete Interrupted Submodule Step**. Review the commits, target entry count and private original-index copy location. The action retains the exact original index bytes, stages the verified target under Git's index lock, acquires the index lock again and rechecks the worktree and receipt before advancing detached HEAD. Named refs, other checkouts and working files stay in place. Additions and deletions are eligible when the working tree already matches the complete target.

The index and HEAD are two publication steps. If interrupted after the index is staged, reopen the same action. It offers to move only HEAD after verifying the retained preimage, exact target index bytes and worktree. A competing Git index lock, changed files, altered custody, unrelated staged entries or an attached HEAD prevents the update. If an interruption left a Git lock in place, inspect that lock before recovery. The action leaves existing locks alone. The CLI uses `--inspect-finish-whole RECEIPT` and `--finish-whole RECEIPT TOKEN` under the same grants. [Beta3 whole-step evidence](../logs/development/beta3-p0-submodule-finish-whole/manifest.json)

### Restore a complete step from the original-index copy

Once every working file already matches the recorded original tree, choose **Project > Tools > Restore Complete Interrupted Submodule Step**. The action checks the retained original-index copy from the same receipt. If HEAD remained at the original commit, it restores the exact archived index bytes and leaves HEAD and its reflog in place. If the same receipt completed detached HEAD, it verifies the exact Git reflog entry, then restores the index and detached HEAD in that order. Named refs, working files and the private index copy are preserved.

If interrupted after restoring the index, repeat the same action. It then moves only detached HEAD and preserves the restored index inode. A stale or unrelated HEAD transition, missing or changed custody, unverified staging, and changes to original working files cause refusal. The CLI uses `--inspect-restore-whole RECEIPT` and `--restore-whole RECEIPT TOKEN` under the same grants. [Beta3 restore evidence](../logs/development/beta3-p0-submodule-restore-whole/manifest.json)

### Restore detached HEAD when the original index and files remain

If the recorded target became the detached HEAD while the index and all tracked file contents stayed at their original versions, choose **Project > Tools > Restore Detached Submodule HEAD for Original Files**. Confirm the target-to-original commit pair. The tool accepts the exact recorded original index or an index that matches a fresh, byte-for-byte rebuild from the original Git tree. It verifies every working file against that tree, checks the latest HEAD reflog transition, and checks the other repositories in the receipt. With the index locked, a prepared Git ref transaction restores the original detached HEAD. Named branches, the existing index and every working file stay in place.

The same path and size constraints apply as for finishing a detached checkout. The command refuses edited files, a changed index, stale HEAD history, attached checkouts and an existing index lock. After restoring HEAD, inspect the original recovery record to confirm the exact pre-checkout state. [Beta3 HEAD restoration evidence](../logs/development/beta3-p0-submodule-partial-rewind/result.json)

### Restore the index when all working files match the original

If the working files match the original commit but the shared index contains the complete target tree, choose **Project > Tools > Restore Recorded Submodule Index for Original Files**. Detached HEAD can still point to the recorded target or already be original. The confirmation names the exact commit that remains checked out. The tool verifies the staged modes and blob IDs against the target tree and separately verifies the working files against the original tree. With Git's index lock and a prepared verification of detached HEAD held, it builds the original stage-zero entries in a private index and installs the index in one rename.

If HEAD is still at the recorded target, run **Restore Detached Submodule HEAD for Original Files**, including after restarting the editor. This action accepts the restored index when its bytes still match a fresh rebuild. Changes to the rebuilt index, even layout-only changes with the same staged entries, require inspection. Working files and named branches remain in place through both steps.

The original and target may have different ordinary tracked paths. The tool checks the complete original worktree against a private original index and requires exact file and directory spelling. Edited bytes, untracked files, unresolved or hidden index entries, an attached checkout, and a competing index lock prevent restoration. [Beta3 index-then-HEAD restoration evidence](../logs/development/beta3-p0-submodule-index-before-rewind/result.json) · [Beta3 index restoration evidence](../logs/development/beta3-p0-submodule-partial-index/result.json)

### Finish the index when all working files reach the target

If all working files have reached the recorded target while the original shared index remains byte-for-byte intact, choose **Project > Tools > Finish Recorded Submodule Index for Target Files**. Detached HEAD can be at the original commit or the recorded target. The confirmation names the exact commit that remains checked out. The tool verifies the original index, the complete target tree, and the recorded HEAD transition when HEAD already points to the target. It holds Git's index lock and a prepared HEAD verification while installing target stage-zero entries. Only the index changes.

When HEAD is still original, run **Finish Interrupted Detached Submodule Checkout** after staging. This second action remains available after the editor restarts. It advances only the verified detached HEAD. Git may append a reflog entry. If interrupted between the two actions, inspect the original recovery receipt and continue with the same second action. Named branches and working files stay in place through both actions.

Ordinary tracked additions and deletions are eligible when the entire target worktree already exists with exact spelling. A private target index detects leftover old files and missing target files. A changed original index, a HEAD change after confirmation, stale target reflog, attached HEAD, edited working files, or a competing lock prevents completion. [Beta3 staged-then-HEAD recovery evidence](../logs/development/beta3-p0-submodule-index-before-head/result.json) · [Beta3 differing-path index tests](../logs/development/beta3-p0-submodule-index-paths/result.json)

### Restore a single missing target file

Choose **Project > Tools > Recover Missing Submodule Target File** when exactly one ordinary target file is missing after a recorded step. Other working files must match the target, with the bounded mixed-file case below. Both root files and files under existing ordinary directories are supported. The original or target detached HEAD and either complete stage-zero index are supported. The confirmation identifies the missing path. The tool binds the exact parent directory identities, verifies the target Git blob and complete checkout, and publishes the file with an exclusive macOS rename so an existing path is preserved.

The operation keeps existing working files, the index, refs, and the receipt in place. For files in subdirectories, every parent must already exist with the recorded spelling. Parent aliasing, symlinks, missing parents, or replacement detected on recheck prevent recovery. The exclusive rename publishes against the opened directory and preserves an occupied name. macOS provides no atomic ancestry check with that rename. If another process moves an opened parent after its final check, the file may land in the moved directory and verification reports displacement. Recovery also refuses extra or edited files, altered staging, and competing locks. The same action handles several verified missing paths in separate confirmations. If needed, use the index and detached checkout completion steps after recovery. An interrupted helper can leave a Git lock or a private preparation file in the submodule administration directory. A subsequent attempt must inspect any remaining lock before continuing. [Beta3 nested-file recovery evidence](../logs/development/beta3-p0-submodule-missing-nested-file/result.json) · [Beta3 root-file recovery evidence](../logs/development/beta3-p0-submodule-missing-root-file/result.json)

### Restore a single missing original file

Choose **Project > Tools > Recover Missing Submodule Original File** when exactly one ordinary original file is missing. Other working files must match the original, with the bounded mixed-file case below. The action verifies the original Git blob and accepts an original or target detached HEAD with either complete, verified stage-zero index. It supports a root file or a file under existing verified directories. Publication uses the same parent checks, exclusive rename and final rewalk as target-file recovery.

If the index and detached HEAD remain at the target, first restore the original index and then restore the original detached HEAD. Those actions can run in separate editor sessions. An occupied path, changed staging, missing parent or edited file causes refusal. This action restores one file per confirmation. [Beta3 original-file recovery evidence](../logs/development/beta3-p0-submodule-missing-original-file/result.json)

### Restore multiple missing files

The missing-file action handles up to 32 missing ordinary files across existing directories. It checks the complete set of missing paths, parent identities and recorded blobs before displaying a path for confirmation. A missing structural replacement is offered before an independent path. Within the eligible paths, the helper uses sorted order. Each file is limited to 1 MiB, and all verified working files and missing blobs together are limited to 8 MiB. Each confirmation creates only its displayed file and reports how many remain. Continue with a fresh confirmation after each file, including after restarting the editor.

If the recorded commit pair has no file/directory replacements, the same action can use the full 64-file budget in one existing non-root parent. Both trees must track every missing path, and that parent needs an unchanged tracked witness. Confirmation rechecks the parent and the existing files. The action recovers one file at a time and preserves the Git index and detached HEAD. [Beta3 single-parent recovery](../logs/development/beta3-p0-submodule-single-parent-recovery/manifest.json)

The single-parent budget also applies when the recorded file/directory replacements are complete on the selected side. Every missing file must be outside those slots. The helper verifies the recorded paths, identities and bytes of the completed slots, then rechecks them at confirmation. Missing, incomplete, edited or opposite-side slots still require their own recovery. [Beta3 single-parent recovery after structural replacement](../logs/development/beta3-p0-submodule-single-parent-verified-structure/manifest.json)

When a verified destination structural directory is present and lacks only tracked loose leaves, the action can restore those leaves first, then recover the ordinary files in one existing witnessed parent. The 64-file budget covers both categories combined. This path requires the exact layout and recorded contents of the existing structural directories. A missing structural or ordinary subtree, an opposite-side slot, an absent ordinary witness or a late occupation prevents this form of recovery. [Beta3 partial structure with one ordinary parent](../logs/development/beta3-p0-submodule-single-parent-partial-structure/manifest.json)

The same combined budget applies when whole recorded structural slots are missing and the other slots are complete on the selected side. Restore complete directory slots or their verified missing ancestors with the Directory action. Use the File action for a missing complete structural file under an existing parent, then continue with the ordinary files. Each absent structural anchor must account for all its tracked leaves and stay within the directory limit. An unrelated absent subtree or an occupied path prevents publication. [Beta3 whole structure with one ordinary parent](../logs/development/beta3-p0-submodule-single-parent-whole-structure/manifest.json)

Whole recorded slots can also coexist with loose missing leaves of another verified destination structure. Restore the whole directory and file slots through their respective actions, then restore the loose structural leaves and the ordinary files. Every incomplete destination directory still needs a surviving recorded file, and the ordinary parent needs an unchanged tracked witness. The 64-file combined budget, per-subtree limit, exact mixed stage-zero index and confirmation identity checks apply. A missing interior directory can also be restored before the ordinary files if its existing parent contains a surviving recorded structural sibling. Restore any fully missing slots or witnessed structural ancestors first. The ancestor must have the same ordinary tracked path set in each tree, and its existing parent must have an unchanged tracked witness. Each directory action publishes one complete verified subtree without replacing existing directories. One complete opposite-side slot can remain in place while the verified structural prerequisites and the witnessed ordinary group are recovered. Confirmation rechecks that slot along with the original snapshot. Only after the last missing file has been restored does the editor offer its separate exchange. The exchange retains the displaced file or directory with its inode and receipt. [Beta3 retained-slot recovery](../logs/development/beta3-p0-submodule-retained-during-grouped-recovery/manifest.json).

If a destination directory installed by an earlier structural exchange has lost every tracked file, the same missing-file and missing-directory actions can use that exchange's archive as the directory witness. This requires a unique archive for the same receipt, path and direction. The archive must still hold the exact recorded opposite layout. The live directory and any otherwise unverified existing interior directories must match the archived prepared identities, and the verified Git trees supply the replacement bytes. Each confirmation rechecks the archive and directory identities before creating one missing entry. An absent or changed witness, a replaced directory, or a competing occupant prevents publication. [Beta3 archived directory custody evidence](../logs/development/beta3-p0-submodule-archived-directory-custody/manifest.json)

The same workflow supports two independent opposite-side slots when each complete layout matches its recorded tree. Once all missing files have been restored, the Tools menu offers the verified layouts in stable path order. Each confirmation exchanges one slot and retains its receipt and displaced path. A later confirmation preserves the previous archive and its directory and file identities. [Beta3 two-slot recovery](../logs/development/beta3-p0-submodule-two-retained-layouts/manifest.json)

Three complete opposite-side slots can also remain in place during grouped missing-file recovery. Each slot must match its recorded layout, and the witnessed ordinary parents must be disjoint from all three. The Tools actions recover the verified missing structure and files first, then exchange the retained slots one at a time in path order. Each exchange keeps the displaced layout and its inode in a receipt-bound archive. Changes to a retained slot or its directory identity cause refusal. The existing file, subtree and byte limits apply. [Beta3 three-slot recovery](../logs/development/beta3-p0-submodule-three-retained-layouts/manifest.json)

A witnessed existing ordinary parent can also contain complete missing ordinary subtrees and 33 or more missing loose files. Each missing subtree is a direct child of the same parent, and both trees track the same complete path set. Recover any structural prerequisites first, then confirm each ordinary subtree before its sibling loose files. The combined limit is 64 files, with at most 32 inside each missing subtree. The confirmation binds the common parent identity and checks for late occupation. [Beta3 shared-parent recovery](../logs/development/beta3-p0-submodule-shared-parent-subtrees/manifest.json) [Beta3 witnessed interior recovery](../logs/development/beta3-p0-submodule-witnessed-interior-directory/manifest.json) [Beta3 combined recovery](../logs/development/beta3-p0-submodule-whole-partial-single-parent/manifest.json)

Two disjoint existing ordinary parents can share the same limit of 64 missing files. Each parent must have an unchanged tracked witness, and each missing subtree must be a direct child of a parent that also has missing loose files. The recorded trees must agree on the subtree path set. After structural prerequisites, review and publish each subtree separately before the loose files. Each confirmation binds both parent identities. A new entry or a byte-identical parent replacement invalidates confirmation. [Beta3 paired-parent recovery](../logs/development/beta3-p0-submodule-witnessed-parent-pair/manifest.json)

The two-parent recovery also supports up to two verified retained structural layouts outside both ordinary parent paths. Complete the missing structural prerequisites and both ordinary groups before reviewing the remaining exchanges. Each exchange has its own confirmation and retains the original file or directory and its inode in the recovery archive. [Beta3 paired parents with retained layouts](../logs/development/beta3-p0-submodule-retained-parent-pair/manifest.json)

The expanded ordinary grouping can span up to four independent witnessed parents. One of those parents can hold more than 32 missing loose files when the combined 64-file budget still fits. Complete each verified missing subtree before its loose files. The existing 32-file bound applies to each individual subtree. Witnessed parents may nest if every missing entry belongs directly to an existing parent and its publication cannot occupy another witnessed parent. Parent paths overlapping an opposite-side structural slot still cause refusal. Two retained structural layouts can stay in place while the editor restores the ordinary groups. Each later exchange keeps its own confirmation and archive. [Four-parent beta3 recovery](../logs/development/beta3-p0-submodule-four-witnessed-parents/manifest.json) [Nested parent recovery and refusal evidence](../logs/development/beta3-p0-submodule-nested-witnessed-parents/manifest.json)

For 33 to 64 missing loose ordinary files, the action can restore one file per confirmation across multiple existing parents. Each parent must contain an unchanged tracked witness and have at most 32 missing files. Every missing file must be tracked in both trees; independent additions and removals must already match the chosen side. Independent file/directory slots may be complete on either recorded side, with every missing file outside them. Verify and recover the ordinary files first, then exchange any remaining structural slots separately. The total byte limit and per-confirmation identity checks still apply. A parent replacement or an occupied path prevents publishing a recovery file. [Native Git and Tools evidence](../logs/development/beta3-p0-grouped-missing-ordinary-files/manifest.json)

Up to 32 existing files in total may still contain verified opposite-side bytes. They may be at common tracked paths or paths tracked only on that side. The helper verifies the present paths using an isolated index when an opposite-side-only file remains. After restoring the missing files, run the named completion or restoration action separately for each remaining file. Each step keeps the displaced file with its receipt and inode. The index, refs and receipt remain in place. An unverifiable parent, an occupied path, more than 32 missing files, more than 32 opposite-side files, an unrecorded edit or an untracked file prevents recovery. Use the directory recovery action for a wholly missing subtree. For ordinary files under existing verified parents, the index may contain stage-zero choices from both recorded trees. Each confirmation creates one file without settling staging or advancing HEAD. The helper checks the exact index identity and bytes before and after publication. An unrelated staged object, hidden flags, a split index or an index change after preview prevents publication; a change detected afterward is reported and the created file remains available for inspection. For absent directories, use the separate directory action below. [Beta3 missing-file mixed staging evidence](../logs/development/beta3-p0-submodule-missing-file-mixed-staging/result.json) · [Beta3 bounded recovery evidence](../logs/development/beta3-p0-submodule-bounded-missing/result.json)

### Restore missing target subtrees

Choose **Project > Tools > Recover Missing Submodule Target Directory** when at least one entire tracked subtree is absent. The helper verifies every missing root and loose file under its existing parent. It offers a missing structural replacement before an independent subtree. Within the eligible roots it uses path order. The confirmation shows the selected root and file count. The detached HEAD may be on either recorded side. The verified index may contain stage-zero entries from both sides if the recorded trees have no file/directory overlaps. The confirmation shows when it will preserve mixed staging. Split indexes, hidden entries, unrelated staged blobs and changes after confirmation are refused. The working files must match the target, with the bounded file exchanges below. The plan covers up to 32 missing ordinary files across absent subtrees and loose files. The existing 1 MiB per-file and 8 MiB complete-worktree limits apply. [Beta3 32-file subtree evidence](../logs/development/beta3-p0-submodule-single-directory-32/result.json)

For 33 to 64 missing files across the verified ordinary and structural paths, the directory action can restore one independent whole subtree per confirmation. Structural paths count toward this total even when 32 or fewer ordinary files are missing. [Combined count evidence](../logs/development/beta3-p0-grouped-combined-recovery-limit/manifest.json) The plan may also include missing loose files under existing parents. Every missing file must be tracked in both trees. Independent additions and removals must already match the chosen side and cannot be under a missing subtree. Existing opposite-side structural slots remain in place while ordinary files are recovered. Their paths and inode identities are checked each time, including during final publication. Restore each wholly missing independent structural slot before continuing with the ordinary paths. Choose the file action for a missing structural file under an existing parent. The directory action can recover a complete missing structural subtree or the topmost absent ancestor enclosing one or more whole slots. For an ancestor, the two recorded trees must have identical ordinary path sets beneath it, and its existing parent must contain an unchanged tracked witness. The action restores that entire ancestor by exclusive publication. The ancestor can contain up to 32 files, and all missing structural and ordinary paths must fit within 64 files combined. After each restoration the review identifies the next applicable action. The same plan can include a present destination directory with a surviving verified file, even when another structural slot is wholly missing. Recover the whole slots first, then finish the verified destination directories, then restore the grouped ordinary paths. [Combined structural recovery evidence](../logs/development/beta3-p0-grouped-absent-and-partial-structure/manifest.json) Use the file action for a missing loose structural file and the directory action for a wholly absent interior subtree. The helper verifies the surviving directory contents, keeps the combined 64-file limit and leaves complete opposite-side slots in place for a later confirmation. [Partial structural directory](../logs/development/beta3-p0-grouped-partial-structure/manifest.json) [Missing structural ancestor](../logs/development/beta3-p0-grouped-missing-structural-ancestor/manifest.json) Every missing subtree's existing parent and every loose-file parent must contain an unchanged tracked witness. Each subtree and each loose-file parent can account for up to 32 missing files. After restoring the subtrees, switch to the file action and confirm each remaining file. An unverified group, an oversized group, or a path occupied after preview prevents grouped recovery. [Native Git and Tools evidence](../logs/development/beta3-p0-grouped-missing-mixed-ordinary/manifest.json) · [Already completed additions and removals](../logs/development/beta3-p0-grouped-missing-completed-path-set/manifest.json) · [Completed structural replacements](../logs/development/beta3-p0-grouped-missing-completed-structure/manifest.json) · [Pending structural slots](../logs/development/beta3-p0-grouped-missing-pending-structure/manifest.json) · [One missing structural slot](../logs/development/beta3-p0-grouped-missing-absent-structure/manifest.json) · [Multiple missing structural slots](../logs/development/beta3-p0-grouped-missing-multiple-absent-structure/manifest.json)

The directory action also supports 65 to 96 missing ordinary files across three or four complete missing subtrees. Each subtree can contain up to 32 files and must have a separate existing parent with an unchanged tracked witness. In a four-subtree plan, the existing parents must be pairwise non-nested. The recorded trees must agree on every missing path. Confirm each subtree separately. Every confirmation checks all remaining absent destinations, their parent identities, the receipt and index, including after an editor restart. The expanded budget applies to complete ordinary subtrees without missing loose leaves or structural replacements. [Three-directory evidence](../logs/development/beta3-p0-submodule-three-ordinary-directories/manifest.json) · [Four-directory evidence](../logs/development/beta3-p0-submodule-four-parent-ordinary-96/manifest.json)

A grouped plan can consist entirely of structural paths. Two verified structural subtrees can exceed the single-action limit in aggregate. The action restores a wholly missing slot first, then completes a partially present destination directory with a surviving verified leaf. Each published subtree remains limited to 32 files, within the same 64-file combined limit. [Official beta3 and real Git evidence](../logs/development/beta3-p0-grouped-structural-only/manifest.json)

Grouped recovery also accepts several partially present destination directories. Each must have a surviving verified destination file, and the missing portions must fit the same 64-file overall limit and 32-file limit for each missing subtree or existing loose-file parent. Confirm each missing subtree separately. [Verified directional fixtures](../logs/development/beta3-p0-grouped-partial-structural-directories/manifest.json)

A plan within the 32-file single-action limit can combine an incomplete structural destination directory with a separate ordinary subtree. Restore the verified structural interior first. Every recovered ordinary file must be tracked on both recorded sides and have a tracked witness in its existing parent. A source-only file already absent from the subtree stays retired. [Recorded retirement evidence](../logs/development/beta3-p0-recovery-after-retirement/manifest.json) An opposite-side structure remains in custody until a separate exchange. [Mixed small-plan evidence](../logs/development/beta3-p0-small-partial-ordinary-recovery/manifest.json)

A small plan can also combine an entirely missing ancestor with a separate, partly present structural directory. Restore the whole ancestor first. Its existing parent needs an unchanged tracked witness, and the ordinary paths inside the missing ancestor must match in both recorded trees. Continue with the witnessed partial slot, then recover any independent ordinary paths. The plan also works when every other structural slot already matches the requested side. [Completed-slot evidence](../logs/development/beta3-p0-finished-slot-ancestor-recovery/manifest.json) A retained opposite slot still requires separate confirmation. [Headless and native Git evidence](../logs/development/beta3-p0-small-ancestor-partial-recovery/manifest.json)

The helper builds the selected subtree behind a private directory in the submodule Git administration area. It verifies bytes, names and directory identities before one exclusive rename. Each subsequent subtree requires a fresh confirmation, which can run after restarting the editor. The result names the action for any remaining loose files or the separately verified exchange. An occupied name, alias, unexpected file or changed parent causes refusal. Existing working files, Git refs and the index stay in place. If a writer bypasses the held index lock and the change is detected after publication, the tool reports the published path and leaves it available for inspection. [Beta3 mixed-staging directory recovery evidence](../logs/development/beta3-p0-submodule-missing-directory-mixed-staging/result.json) · [Beta3 multi-subtree recovery evidence](../logs/development/beta3-p0-submodule-missing-directory-set/result.json) · [Beta3 32-file scattered recovery](../logs/development/beta3-p0-submodule-scattered-missing-32/result.json)

A parent that another process moves after the last identity check can displace the new subtree into the opened directory. The final rewalk reports that displacement. The exclusive rename preserves an occupied name. If preparation is interrupted or a later check refuses publication, a nonempty private preparation directory may remain under the submodule's Git administration area. The helper deliberately preserves those contents for inspection and removes only its own empty wrapper. [Beta3 directory recovery evidence](../logs/development/beta3-p0-submodule-missing-directory/result.json)

### Restore missing original subtrees

Choose **Project > Tools > Recover Missing Submodule Original Directory** for the reverse direction. The tool verifies the original Git blobs and parents, and publishes one entire subtree per confirmation. It uses the same count, byte limits, exclusive rename and parent checks as the target action.

The detached HEAD and verified index can remain at either recorded side. The same verified mixed-staging rules apply; restoring working files does not settle staging or advance HEAD. If both remain at the target, restore the original index and then the original detached HEAD through the existing recovery actions. These can run in separate editor sessions without changing the recovered subtree. When only individual files are missing under existing parents, use the original-file action. An occupied destination, changed file contents or unsupported staging prevent recovery. [Beta3 original-directory recovery evidence](../logs/development/beta3-p0-submodule-missing-original-directory/result.json)

### Restore missing subtrees before exchanging existing files

A directory recovery plan can include up to 32 ordinary files that still contain their verified opposite-side bytes, including files tracked only on that side. All other present paths and files must match the chosen direction. Restore each verified subtree and any remaining loose files first. The last recovery action shows how many files still need an exchange and names the corresponding action. Exchange each file in its own confirmation, including after restarting the editor. Each exchange retains the displaced bytes and inode. Edited or untracked files prevent directory recovery. More than 32 opposite-side files require witnessed groups as described below. The ordinary directory recovery size, ownership and ancestry boundaries apply. [Beta3 subtree and two-file exchange evidence](../logs/development/beta3-p0-submodule-subtrees-and-two-exchanges/result.json) · [Beta3 paired exclusive recovery evidence](../logs/development/beta3-p0-submodule-paired-exclusive-recovery/result.json)

### Complete one existing file in a verified mixed checkout

Choose **Project > Tools > Complete Interrupted Submodule Target File** when between one and 32 ordinary files tracked at the same paths still match their original blobs, and at least one other working file matches the target. Every working file must match one recorded side. Detached HEAD can remain on either recorded side. The index can contain either complete tree or verified mixed stage-zero entries drawn from both recorded trees. The confirmation identifies the file to exchange, and unknown contents, absent files and untracked paths cause refusal. Each confirmation exchanges or retains a single file and shows how many remain. Reopening the editor retains the same verified recovery record and can resume the next file. The checkout remains subject to the 8 MiB verification bound.

When 33 to 64 files remain on the other recorded side, each affected existing non-root parent must have an unchanged sibling file tracked on both sides. Each parent can contain up to 32 pending files. Each pending entry must match the recorded source. The recovery menu can exchange common files or retire a source-only file, retaining its original bytes and inode in the recovery archive. Every confirmation names one file and verifies all participating parent identities before and after publication. The same verified group can follow a missing-file or directory recovery. Root files and unwitnessed parents remain subject to the earlier bounds. [Official beta3 menus and native Git evidence](../logs/development/beta3-p0-grouped-opposite-file-exchange/manifest.json) [Grouped retirements and exchanges](../logs/development/beta3-p0-submodule-grouped-retirements/manifest.json) [Beta3 32-file exchange and retained export evidence](../logs/development/beta3-p0-submodule-opposite-files-32/result.json)

When 65 to 96 files remain across three or four independent existing non-root parents, each parent must have an unchanged tracked sibling on both sides and at most 32 pending files. Every pending path must be tracked on both sides, and the checkout must have no structural replacement slots. The same limit also applies when a separately confirmed missing-file recovery leaves that checkout. Confirm each exchange individually. [Three-parent evidence](../logs/development/beta3-p0-submodule-three-parent-exchanges/manifest.json) · [Four-parent evidence](../logs/development/beta3-p0-submodule-four-parent-ordinary-96/manifest.json)

The helper prepares the target file beside a receipt in a private submodule Git administration directory. It compares both files and their identities immediately before an atomic exchange. The exact former working-file inode stays at the reported `retained` path, so subsequent writes through an open descriptor can still be recovered. The index, refs and other working files stay in place. When the files match the current detached HEAD, run **Repair Mixed Recorded Submodule Index** separately if a mixed index needs repair. The exchange never changes staging. If the index was already the complete target, use the detached checkout completion action when needed. With the files at the target, mixed staging and original HEAD, there is no automatic combined index repair and HEAD advance. A split index, a staged blob outside the two recorded trees, an unmerged or hidden entry, or an index replaced after preview prevents the mixed-staging exchange. [Beta3 ordinary mixed staging evidence](../logs/development/beta3-p0-submodule-ordinary-mixed-staging/result.json)

If a concurrent writer changes the displaced file between comparison and exchange, the helper attempts a checked reverse exchange. If occupancy or identity cannot be established, it reports the retained directory and preserves both exchange slots for inspection. macOS provides no atomic comparison and exchange against an independent writer. A late parent move can displace the exchanged path and is checked by the final ancestry rewalk. [Beta3 mixed file completion evidence](../logs/development/beta3-p0-submodule-mixed-file-completion/result.json)

### Restore one existing file in a verified mixed checkout

Choose **Project > Tools > Restore Interrupted Submodule Original File** when between one and 32 ordinary files tracked at the same paths still match their target blobs, and at least one file already matches the original. Every working file must match one recorded side. Either recorded detached HEAD and the same verified index shapes as forward completion are supported. The helper exchanges the selected file for the verified original bytes and retains the displaced target inode. The version 2 receipt names the two directions and the recorded destination blob. Edits through an open descriptor remain with the retained inode.

If the index and HEAD remain at the target, use the index and detached HEAD restoration actions after the file exchange. These can run after restarting the editor. The same comparison, custody, checked reverse exchange and non-atomic ancestry boundaries apply as for forward completion. [Beta3 reverse mixed file evidence](../logs/development/beta3-p0-submodule-mixed-file-rewind/result.json)

### Continue after tracked additions and deletions are already in place

The mixed checkout can have different original and target path sets. Forward completion requires every target-only path to contain its recorded bytes. Reverse recovery applies the same rule to original-only paths. When paths exclusive to the other side are already absent, the tool verifies the layout with a private destination index and exchanges only the displayed file tracked on both sides. The index and refs stay in place. A missing required path or untracked content prevents the exchange. Recorded file/directory replacements use the structural recovery path below. [Beta3 differing-path mixed recovery evidence](../logs/development/beta3-p0-submodule-mixed-recovery-path-sets/result.json)

### Retain a file tracked only on the opposite side

The same forward and reverse file actions can retain an opposite-only ordinary file once every destination path exists. Up to 32 files can be on the opposite side, including any common paths still awaiting exchange. The helper verifies all tracked bytes using a private index of the observed state. The preview identifies the path that will leave the worktree and be retained with the receipt. Each confirmation moves one original inode to its private retention directory. A fresh confirmation can then retain another opposite-only file or exchange a common file. The checkout's index, refs and empty parent directories stay in place.

A competing edit invalidates the confirmed snapshot. If the file changes after the final comparison, the helper attempts a checked restoration into the now absent source path. If that path was reoccupied, the later contents remain in the archive and the refusal reports its location. macOS compares and renames in separate calls. Both current-history and exact-receipt lookup use the retirement record to verify the original blob, destination absence in the recorded tree, and preserved inode before exporting. [Beta3 opposite-only file recovery evidence](../logs/development/beta3-p0-submodule-retired-exclusive-files/result.json)

### Continue when two files remain

If two recorded files still need exchanging, the confirmation shows the first path in sorted order and notes that another verified file remains. Each confirmation exchanges one file and keeps an independent custody receipt. Run the same action again after the first exchange, including after restarting the editor. Each preview verifies the entire worktree and the confirmation checks its file identities again. Two-file forward and reverse recovery preserve the index and refs throughout. A new edit or an untracked file prevents the next exchange. [Beta3 two-file mixed recovery evidence](../logs/development/beta3-p0-submodule-two-file-mixed-recovery/result.json)

### Export a retained file or directory after restarting the editor

Choose **Project > Tools > Export Retained Submodule Exchange File** to list the displaced paths for the latest verified submodule recovery chain. The list includes retained paths from earlier steps referenced by that chain and identifies the submodule that owns each one. Select an original or target copy and an existing private output directory outside Git. The list marks files whose retained inode received later writes. The helper verifies the receipt, recorded Git blobs and displaced inode, then copies the currently verified bytes and reports their SHA-256. It preserves any existing output file.

Version 1 and version 2 exchange receipts and version 1 retirement receipts are supported. A prepared slot that never displaced the recorded inode is omitted. A replaced inode, unstable bytes, damaged witness or inaccessible Git object prevents export. No repository write grants are needed. An independent recovery record does not expose other history. The helper verifies the entire predecessor chain and the selected archive's owning record. It inspects at most 32 candidate archives and refuses when the chain or chosen bytes change after preview. [Beta3 historical exchange export evidence](../logs/development/beta3-p0-submodule-retained-exchange-history/result.json) · [Beta3 retained exchange export evidence](../logs/development/beta3-p0-submodule-retained-exchange-files/result.json)

For a directory displaced by structural recovery, the same menu offers a ZIP copy. The ZIP contains the full verified directory under `files/` and a `manifest.json` with the recovery receipt, path, side, per-file SHA-256 and length, and in-place edit markers. Structural files are exported as raw binary copies. Both layouts in the structural custody record must match the original and destination Git objects. Every retained file and directory must keep its recorded identity and path. In-place file saves on the retained inode can be exported. Replaced files or directories, symlinks, and missing or extra members prevent export. Confirmation checks the previewed snapshot again before copying. Structural export uses the existing recovery limits of 1 MiB per file and 8 MiB in total. [Beta3 retained structural export evidence](../logs/development/beta3-p0-submodule-retained-structural-export/result.json)

### Find a retained file or directory by exact receipt

When a separate checkpoint replaces the latest recovery chain, choose **Project > Tools > Find Retained Submodule File by Receipt**. Enter the complete 64-character recovery receipt ID from the earlier operation. The helper checks that receipt and its predecessor chain under the same registered project, then lists only displaced paths owned by that exact record. Select a retained file or directory and an existing private directory outside Git to export its current verified bytes.

This explicit lookup can find a receipt that no longer appears in the current chain. It leaves all checkouts and archives in place and uses the same no-clobber output and confirmation checks as the ordinary export action. It requires the original receipt and its Git objects to remain available. [Beta3 exact receipt export evidence](../logs/development/beta3-p0-submodule-retained-exchange-exact-receipt/result.json)

### Repair a mixed stage-zero submodule index

Choose **Project > Tools > Repair Mixed Recorded Submodule Index** when the checkout still has a recorded detached HEAD and its complete corresponding working tree, but the index contains a mixture of original and target entries. The confirmation shows the exact detached HEAD whose stage-zero entries will be installed. For each path, the tool verifies that the staged mode and object ID, or an absent entry, are present in the original or target tree. A private index verifies every working file and detects extra or missing files.

Only the Git index changes. Working files, HEAD, its reflog, named branches and other repositories stay unchanged. Unknown staged contents, unmerged stages, hidden flags such as intent-to-add, mixed working-file bytes, attached HEAD or an unexpected target reflog cause refusal. [Beta3 mixed-index recovery evidence](../logs/development/beta3-p0-submodule-mixed-index/result.json)

### Export verified submodule working and staged files

Choose **Project > Tools > Export Mixed Recorded Submodule Files** when either the working files or the Git index contains a mixture of recorded original and target content. The working files can already match one complete recorded side while staged entries are mixed. The tool checks the latest recovery receipt, detached HEAD, physical bytes, and original or target stage-zero entries. Enter an existing private directory outside Git and confirm the inspected snapshot.

The ZIP contains working bytes under `files/` and staged Git blob bytes under `staged/`. The version 2 manifest records the commit IDs, receipt, index digest, and separate original, target, or shared classifications and SHA-256 digests for both sets. Present staged entries also include their Git blob ID and file mode. Each absent entry is recorded with `present: false` in the corresponding set. Each file is limited to 1 MiB, with a separate 8 MiB total for working and staged data.

The export copies verified bytes and leaves working files, the Git index, refs, and recovery receipts untouched. Confirmation rechecks the snapshot and any existing output file is preserved. Unknown bytes or index entries, hidden or unresolved index entries, untracked files, ambiguous spellings, and destinations inside Git cause refusal. [Beta3 staged-file export evidence](../logs/development/beta3-p0-submodule-staged-file-export/result.json) · [Beta3 differing-path export evidence](../logs/development/beta3-p0-submodule-mixed-export-paths/result.json)

When the same path is a file in one recorded tree and a directory in the other, export accepts either the verified working file or the complete verified subtree. The index can contain the opposite layout in its separate `staged/` ZIP namespace. The manifest records the path's absence as a file on the directory side, and records blocked descendants as absent on the file side. Partial subtrees, symlinks, unexpected files and changed bytes prevent export. Confirmation also rechecks the file and directory identities, so a parent replacement with the same descendant bytes is refused. The ZIP contains the verified bytes read during confirmation. [Beta3 overlapping-path export evidence](../logs/development/beta3-p0-submodule-structural-export/result.json)


### Complete or restore a verified file/directory replacement

Use **Complete Interrupted Submodule Target File** or **Restore Interrupted Submodule Original File** in **Project > Tools**. The confirmation names one path and shows both kinds when a recorded tree replaces a regular file with a complete directory, or the other way around. It requires an exact write and switch grant, a verified receipt, the original or target detached HEAD and a verified index. For a structural recovery, the index can also mix original and target stage-zero entries, provided it has no overlapping file and directory paths, unmerged entries, hidden flags, or unrecorded blobs. Split indexes with entries stored in a separate file remain unsupported in this mode. The confirmation states when it will preserve mixed staging. Run the same action for each remaining structural path, then use it to exchange any remaining verified ordinary files. Existing index bytes and inode, HEAD, refs, and recovery receipts stay in place. If you restore the complete working tree for the current detached HEAD, you can then use the separate **Repair Mixed Recorded Submodule Index** action.

The helper prepares the recorded replacement from its verified Git blobs. On the same macOS volume it exchanges both slots in one operation. The preview and commit check the path, subtree bytes and file and directory identities. The displaced path, including its directory and file inodes, stays under the submodule's private Git administration. The result names that path. An edit after the last identity check can be retained by the exchange rather than left at its working name. The helper reports that situation as a refusal with both slots preserved so the later edit remains recoverable. A staged change detected before publication prevents the exchange. The helper holds Git’s index lock and rechecks the index after publication; it never rewrites staging as part of a worktree exchange. A wholly absent structural slot can be recreated with **Recover Missing Submodule Target/Original File** or **Recover Missing Submodule Target/Original Directory**, according to the chosen side's recorded shape. This also accepts verified mixed stage-zero entries. The slot must be absent under an existing verified parent, and other present structural slots must already match the chosen side. The helper checks the rest of the worktree using an isolated index and publishes one verified file or subtree without replacing any newly occupied path. For a partially missing destination directory, use **Recover Missing Submodule Target/Original File** to restore one recorded leaf. The chosen file must be absent beneath existing verified parents, and the other files in the directory must match the recorded destination. The helper retains the directory and its unaffected inodes. It refuses missing ancestors, unrecorded edits, and a leaf or parent that changes after confirmation. Use **Recover Missing Submodule Target/Original Directory** when an entire interior subtree is absent from a verified destination directory. The helper requires all tracked leaves of the selected subtree to be absent, binds its existing parent, and publishes only that subtree; it refuses an occupied path or an unrecorded change to a surviving file. The directory action never replaces an existing subtree. [Beta3 interior subtree evidence](../logs/development/beta3-p0-submodule-missing-interior-subtree/result.json) Once every structural replacement is recorded and fully materialized on the chosen side, the same missing-path actions can restore an independent ordinary file or subtree under a verified parent. The structural paths and their inodes stay in place, and the index and refs remain unchanged. The applicable recovery action offers its missing structural prerequisite first even if an independent name sorts earlier. After confirming that recovery, reopen the action to restore the independent path. [Beta3 prerequisite ordering](../logs/development/beta3-p0-submodule-structural-recovery-order/result.json) · [Beta3 independent-path recovery](../logs/development/beta3-p0-submodule-structural-neighbor/result.json) Layouts containing still-present alternate shapes, nested replacement roots, and whole-group structural transitions remain open. [Beta3 partial structural directory evidence](../logs/development/beta3-p0-submodule-partial-structural-leaves/result.json) [Beta3 absent structural slot evidence](../logs/development/beta3-p0-submodule-absent-structural-slot/result.json) [Beta3 structural recovery evidence](../logs/development/beta3-p0-submodule-structural-completion/result.json) · [Beta3 mixed staging and separate repair evidence](../logs/development/beta3-p0-submodule-structural-mixed-staging/result.json)

## Apply a one-file fast-forward

The macOS CLI can apply an already-local tracker from an explicitly authorized linked checkout. Supply the current branch tip and the incoming commit as full object IDs. The command checks these values against the branch and tracker before preparing Git's ref transaction.

```sh
export GODOT_KOTLIN_VCS_WRITABLE_ROOT=/absolute/path/to/linked-worktree
export GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT=/absolute/path/to/linked-worktree
python3 linked_pull_apply.py "$GODOT_KOTLIN_VCS_WRITABLE_ROOT" \
  --tracker refs/remotes/origin/feature \
  --expect-old CURRENT_FULL_COMMIT_ID \
  --expect-incoming INCOMING_FULL_COMMIT_ID
```

The supported change modifies an existing ordinary file at the root of the linked worktree. By default its Git file mode stays the same. The index must match the current commit. Unstaged edits to other files stay in place. The writer requires a registered independent linked checkout on the same macOS volume as its Git administration directory. Use the larger file-set mode described below for a case-only rename. Symlinked Git metadata, custom checkout attributes, altered file metadata, concurrent Git locks, and previous unresolved journals cause refusal.

A successful apply moves the branch, updates the active index and file, and retains both original inodes in the private completed slot. An interruption or a concurrent unowned change can leave the pending slot and its index lock in place. Apply and rollback recheck the checkout file, parked file and owned index lock immediately before each exchange. An observed late edit, inode replacement or foreign index lock stays at its current path. The journal remains available for inspection. Finalize a verified published journal. Resume or roll back an unpublished journal. Retire the active archive into private history before another apply. The editor dock supports linked same-tree Pull. The Tools menu also supports a verified set of closed text and script files.

## Preview the exact incoming changes

With the Kotlin Git diff addon enabled, choose **Project > Tools > Preview Linked Git Pull** in a registered linked worktree. Enter the full name of an already-fetched tracker, such as `refs/remotes/origin/main`. The Git Diff panel shows the observed commit IDs, whether the tracker can fast-forward the current branch, and their committed patch within the preview size limit. The menu reads Git state and leaves the branch, index and working files in place. Use the separate command below to request a preview that also checks working-file identities and produces an apply confirmation ID.

When the preview identifies an ahead commit with the same tree, use **Project > Tools > Apply Previewed Same-Tree Git Pull** and confirm the displayed old and new commit IDs. The editor process needs exact path grants in `GODOT_KOTLIN_VCS_WRITABLE_ROOT` and `GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT`. The confirmation rechecks the branch, tracker, commit ancestry, Git operation state and linked worktree ownership. It advances only the branch and leaves the working files and index in place, including staged and unstaged edits. A changed, stale or divergent preview, a competing index lock, or a pending recovery journal prevents the update. For a changed tree, use the verified file-set action or the explicit commands below.

After previewing a changed-tree fast-forward, choose **Project > Tools > Verify and Apply Linked Git Files**. The confirmation lists every replacement, addition and deletion. The editor process needs the same two path grants as the earlier action. Set GODOT_KOTLIN_LINKED_PULL_PYTHON to the absolute path of a trusted Python 3.10+ interpreter and GODOT_KOTLIN_LINKED_PULL_TOOL to the absolute path of the repository's linked_pull_apply.py in a trusted directory outside the edited checkout. Keep linked_pull_recovery.py alongside it. The action passes an independently verified preview ID back to the same tool at confirmation.

The action accepts closed .txt, .md, .kt, .gd and .cs files. It supports up to 64 additions, deletions and replacements under up to eight existing owned parent directories per path. It checks the open documents again at confirmation. An unrelated identified text tab can remain open, including its unsaved text and history. Cached affected resources require the verified text replacement described below. The guarded writer also refuses staged changes, conflicting file edits, changed file identities and pending transactions. On success the branch and index advance, and the original files remain in the recovery archive. Use the explicit command for other path shapes or for recovery.

The editor can include ordinary `.json` files in the verified file set. For an open native JSON document, it also checks that the parsed resource still matches the saved buffer and validates the exact incoming blob with Godot's JSON parser before Git writes. The trusted tool supplies preview bytes only to the editor, up to 16 KiB per replacement and 24 KiB across the preview. Close a JSON document if its incoming contents exceed the preview budget or fail to parse. Confirmation refuses a change to the open resource's parsed values after verification. The native reload keeps the same cached JSON resource, installs the incoming values, and retains the tab's earlier undo history. [Beta3 JSON evidence](../logs/development/beta3-p0-linked-json-tabs/result.json)

The locked beta3 editor can refresh an open ordinary UTF-8 `.txt` or `.md` replacement and a native `.gd` GDScript replacement in the existing tab. Confirmation checks the exact tab and cached resource identities, the native document-list path, a clean buffer with no pending redo branch, and byte equality with the old file. For a script it also verifies that cached source matches the buffer. A clean `.kt` tab in the built-in Kotlin editor is eligible when the incoming file digest matches the already loaded Native table for its exact resource path. The native digest comes from the compiled table and is independent of the editable source override. A clean built-in .NET editor tab for a `.cs` source replacement is also eligible when Godot's generic external editor and the C# external editor are both disabled. It reloads the saved source in the same cached script and tab without building or reloading a .NET assembly. A C# source edit or change to external-editor settings before confirmation refuses the Pull. [Beta3 C# tab evidence](../logs/development/beta3-p0-linked-open-csharp/result.json) The old file's modification time must predate the current second. Incoming text must round-trip through the editor without a BOM, NUL or carriage return. After Git publishes, the action verifies the incoming Git blob's SHA-256 against the checkout, asks the native editor to reload, and checks the same buffer against that digest and its saved version. A script refresh checks the original cached script identity and its source digest too. Kotlin also verifies the compiled digest again after publication. A Pull refresh does not rebuild Kotlin. Deploy the matching binding first to refresh an open Kotlin target. A refresh warning reports a completed Git publication separately from a failed editor refresh.

If the incoming Kotlin source was rebuilt from a separate authorized checkout, load its editor library before reopening the Pull confirmation. Keep the original tracked source and staging in the checkout receiving the Pull. The editor verifies the incoming SHA-256 against the loaded Kotlin table. In the headless editor test, a second native image exposes a newly compiled method and the original source remains open until the real Git update. The subsequent targeted refresh keeps the unrelated reader's redo history. The regular staged build also deploys source copies, so build away from the checkout being updated. Loading the native library is an explicit editor operation outside the Git transaction. [Rebuilt Kotlin acceptance](../logs/development/beta3-p0-linked-kotlin-rebuilt-target/manifest.json)

`ScriptEditor.reload_open_files()` can reload every externally changed document and clear a redo branch. The action uses it when native auto-reload is enabled and every external tab is either a verified replacement or an unrelated read-only `.txt`/`.md` view within 1 MiB. An unrelated view must already display its exact on-disk bytes and have empty undo and redo histories. Godot can create a new undo entry for a same-byte reload after the file's modification time changes. The action checks that each unrelated view still matches its original bytes and identity, then removes only the synthetic entry in a history verified empty before refresh. [Beta3 unrelated text view evidence](../logs/development/beta3-p0-linked-reader-tabs/result.json) The verified set of pristine native JSON tabs can instead be refreshed directly if the same witnessed affected document or unrelated saved reader stays active from preview through confirmation. The editor validates all saved buffers, cached resources and incoming bytes, reopens the same resources, restores their carets, and restores the active document last. Other saved native text tabs keep their undo and redo histories. Edits or selection changes after preview, affected history and unresolved external views are refused. [Targeted refresh evidence](../logs/development/beta3-p0-linked-json-local-batch/manifest.json) With the external editor disabled, the edited scene may contain GDScript or a Kotlin script verified to use the built-in editor. Those languages skip the engine's separate scene-script update pass in that configuration. The action still refuses an external scene script of an unverified language or an enabled external-editor workflow.

关联工作树 Pull 可定向重开一个干净的内置 Kotlin 标签，前提是传入源码与已编译注册表的摘要一致。原 Script、运行实例和光标保留，无关文本撤销重做通过。需要重新编译、确认后编辑或切换外部编辑器时拒绝。[验收](../logs/development/beta3-p0-linked-compiled-kotlin-tab/manifest.json)

A verified batch can combine pristine native JSON documents, built-in Kotlin tabs whose incoming source matches their exact compiled digests, and built-in C# source tabs. The editor preflights the entire batch, reopens only those affected documents, and restores the original active tab and carets. An unrelated saved GDScript tab can keep its undo and redo entries even after a same-byte retime. For C#, the running managed instance and loaded assembly stay in place. The incoming source becomes visible in the same cached script resource. The build and assembly reload remain separate actions. An affected tab with history, an unsaved edit, an external-editor configuration or a missing Kotlin digest prevents targeted refresh. [Beta3 targeted mixed-document refresh](../logs/development/beta3-p0-linked-targeted-mixed-tabs/manifest.json) When an unrelated saved text or GDScript reader was active, the local refresh reselects that same native tab. It leaves the reader open and preserves its caret and undo and redo entries. Switching the active tab after preview invalidates confirmation. [Beta3 active-reader refresh](../logs/development/beta3-p0-linked-active-history-reader/manifest.json) A native `.txt` or `.md` reader may also contain an unsaved draft. The same scoped refresh verifies its on-disk bytes separately from its in-memory buffer and preserves both undo and redo branches. A change to either after preview prevents publication. This applies to unrelated text readers when every open affected document passes the existing targeted refresh checks. [Beta3 unsaved-reader refresh](../logs/development/beta3-p0-linked-unsaved-history-reader/manifest.json)

A saved, unrelated Kotlin or C# tab can serve as the active reader for the same scoped refresh. The editor keeps that tab and both history branches in place. The reader's saved text, cached resource, on-disk bytes, and internal editor configuration must agree. A Kotlin reader also requires the matching compiled source digest. The operation refuses changes to those facts between preview and confirmation. The C# assembly stays in place. [Beta3 native script reader evidence](../logs/development/beta3-p0-linked-native-reader-history/manifest.json)

An unrelated native JSON tab can serve as the active reader when its saved buffer, UTF-8 file and cached parsed data match exactly, within the 16 KiB JSON limit. The scoped refresh keeps the native tab and its undo and redo history. Changes to cached data after confirmation opens prevent publication. [Beta3 saved JSON reader evidence](../logs/development/beta3-p0-linked-saved-json-reader-history/manifest.json)

An unrelated native JSON reader can keep an unsaved draft when both the saved file and the current buffer parse within the 16 KiB limit. The cached resource must match one of those exact parsed texts. The native editor may update that cache to the current draft when changing tabs. The active tab, original file and both edit-history directions are preserved. A change after confirmation opens prevents publication. [Beta3 unsaved JSON reader evidence](../logs/development/beta3-p0-linked-unsaved-json-reader-history/manifest.json)

An unrelated JSON reader can retain a malformed unsaved draft when replaying its syntax error from the exact saved text leaves the saved parsed data intact. The live resource must match the saved state or the exact replayed diagnostic state. Both real editor history directions and the original disk file stay in place. Malformed text that clears parsed data, or a concurrent data edit, prevents publication. [Beta3 checked malformed JSON draft evidence](../logs/development/beta3-p0-linked-malformed-json-draft/manifest.json)

An identified, unrelated built-in Kotlin, C# or GDScript tab can also keep an unsaved draft during the scoped refresh. The editor binds the draft, disk bytes, cached source and edit-history versions separately. A Kotlin reader must still match the compiled digest of its saved disk source. At confirmation, a change to any of those witnesses refuses the Pull. After publication the native editor may cache the same validated draft when the editor returns to that tab. The draft and both history branches stay available, and its disk file is not saved. This applies to unrelated readers while the affected documents meet the original pristine refresh rules. [Beta3 native draft evidence](../logs/development/beta3-p0-linked-native-reader-drafts/manifest.json)

The scoped refresh can also retain an unrelated native TextFile tab for a default editor configuration or log extension. The same resource, exact disk bytes, caret, unsaved draft and undo and redo are checked. The official beta3 probe exercises a saved CFG reader and a YAML draft, and refuses a later disk edit. A verified Git update cannot write a changed CFG target through this route. [Beta3 native configuration reader evidence](../logs/development/beta3-p0-linked-native-config-readers/manifest.json)

A manually confirmed linked Git update can use the same scoped refresh with Godot's automatic reload setting disabled. Pristine JSON and verified built-in Kotlin or C# targets reopen individually, preserving the preference and retaining the original active reader. Both in-place drafts and readers with empty history were tested. Affected files that require the global refresh, such as open ordinary text files, remain gated by the native auto-reload setting. [Beta3 explicit scoped refresh evidence](../logs/development/beta3-p0-linked-manual-scoped-refresh/manifest.json)

A targeted update can restore an active, unrelated built-in GDScript tab with an unsaved draft. The native Script must have the exact current buffer source, and the reader witness pins the full embedded resource path and the bytes of the owning text scene. The scoped update leaves the scene file and editor history in place. A scene edit after preview makes the confirmation stale. The global refresh keeps its existing embedded script handling. [Beta3 embedded reader evidence](../logs/development/beta3-p0-linked-embedded-scene-reader/manifest.json)

On the pinned .NET editor, a scoped batch of pristine C# source tabs can refresh while an unrelated Kotlin script attached to the edited scene uses its external editor. Each reopen passes the affected Script to the native scene-refresh filter. The unrelated script keeps its cached source and identity. Managed assemblies and existing instances stay loaded and the unrelated active reader keeps its history. An affected JSON tab in the same scene still prevents publication because its native reopen passes no Script filter. An affected C# tab with pending redo also prevents publication. [Beta3 filtered script-refresh evidence](../logs/development/beta3-p0-linked-filtered-csharp-scene-refresh/manifest.json)

On the .NET editor, an explicit incremental build after a successful C# source Pull can load the new project assembly. For a project whose packages are already restored, the verified command was `dotnet build --no-restore` from the project directory. The stock editor polls the assembly and reloads its collectible managed scripts. Existing scene nodes keep their identities, and the unrelated tab retained its real undo and redo history. The reload also reinitializes unchanged C# scripts from the same project assembly. In the verified compile-error fixture, an ordinary incremental build kept the previous DLL and runtime running. A forced `--no-incremental` failure removed the previous DLL even though its loaded runtime continued. The Git editor action leaves both compilation and managed reload to the separate native workflow. [Stock managed rebuild evidence](../logs/development/beta3-p0-linked-managed-rebuild/manifest.json)

A scoped update can retain an active native API Help page in the same Script Editor tab container as its verified targets. The existing Help control is reselected with its scroll position intact. Switching to a distinct Help page after verification makes the original confirmation stale. [Beta3 native Help reader evidence](../logs/development/beta3-p0-linked-native-help-reader/manifest.json)

The native text or supported script replacement adds one undo step. Undo can reach the earlier saved text and its preceding edit history, and redo can return to the new saved version. An unrelated built-in script keeps its unsaved buffer and both undo directions. An unrelated external tab with existing history or an unsupported document type, a filtered or unidentified target, a Kotlin target without a matching compiled digest, a C# target configured for an external editor, or a target with a pending redo branch remains outside the verified refresh. In the beta3 editor, rewriting an unrelated tab's file with identical bytes and a new modification time is sufficient for a global reload to discard that tab's redo branch. The addon has no public accessor for the private editor timestamp or pending redo operations and no exact per-tab reload. Recovery keeps its separate closed-file checks. [Beta3 text-tab evidence](../logs/development/beta3-p0-linked-text-tabs/results.json) · [Beta3 GDScript evidence](../logs/development/beta3-p0-linked-open-gdscript/result.json) · [Beta3 Kotlin evidence](../logs/development/beta3-p0-linked-open-kotlin/result.json) · [Beta3 scene and redo boundary](../logs/development/beta3-p0-linked-scene-native-refresh/result.json)

To use the expanded limit in the editor, choose **Project > Tools > Verify and Apply Expanded Linked Git Files** after previewing the tracker. The editor waits for local verification and apply to finish. If the tracker is a proven fast-forward with a different tree and its patch exceeds the display budget, the preview shows the commit pair and explains why the patch is unavailable. The Apply action independently verifies the exact change list and confirmation before writing. The same tab protection, write grants and exact confirmation apply.

For a wider CLI transaction, choose `--expanded-file-set` in place of the automatic or deep mode. It accepts up to 128 changes under up to 32 existing owned parent directories per path. Additions and deletions still require their separate switches. Preview and the exact plan check use the same expanded mode. Resume, roll back and inspect the resulting journal with the existing recovery commands. Expanded mode counts original and incoming bytes against a combined 32 MiB limit. Each original or incoming file in expanded mode can be up to 4 MiB. Older modes keep the 1 MiB limit, including the separate cap for Git index metadata. Use recovery tools from the same revision or later for expanded journals containing larger files. Expanded journals can use up to 128 KiB to record long paths and parent identities. Preview and apply reject a path and parent-identity table that already exceeds that limit before creating a recovery directory. Apply checks the full manifest again after adding the remaining recovery fields.

For up to 256 changes under up to 64 existing owned parent directories, select **Project > Tools > Verify and Apply Larger Linked Git Files** or pass `--larger-file-set` to both CLI preview and confirmation. This mode accepts up to 8 MiB per file version and 64 MiB of original and incoming blobs combined. The v12 journal uses up to 512 KiB for the manifest. The Git index cap remains 1 MiB. This mode keeps the same grants, tab checks, path spelling checks, no-overwrite rules and commit-pair proof. It rechecks the exact target and locks at each exchange, rescans all slots at intervals of at most 32 exchanges, and verifies the entire transaction before exchanging the index and before publishing the branch. Use these recovery tools or a later version for a v12 journal.

Larger mode can stage missing directory trees in the private journal when changes inside each tree only add ordinary files. A new tree can start at the checkout root or inside an existing owned parent. The writer records each planned directory identity and publishes each empty tree in one exclusive rename before installing any tracked file. The same transaction can add, replace, or delete eligible files under existing owned parents, with the usual grants. The editor confirmation displays each new directory alongside the file changes. Pull acquires the Git locks and publishes the directories in order without replacing occupants. An interruption during that step can resume from the verified directory prefix. Rollback restores the tracked files, index and ref, retains each directory already published, and leaves the remaining ones absent. It reports retained names under `retained_directories` for multi-directory journals and `retained_directory` for single-directory journals. An untracked occupant or a replaced directory blocks unsafe recovery.

A deletion of the last tracked file leaves its checkout directory in place. On the tested macOS APFS volume, deleting by volume object ID can remove a directory that has just moved. A kernel path filter also accepts case- and Unicode-equivalent spellings. The writer therefore retains visible directories in both deletion and rollback. Directory renames remain pending. Use matching recovery tools for a journal recording a created directory.

Larger mode accepts independent case-only or canonically equivalent Unicode renames of ordinary files within existing parents. A batch can include other supported changes. Enable both additions and deletions. Preview lists each original immediately before its incoming spelling. Apply parks the original before installing the new spelling. Resume and rollback verify both journal slots and the spelling present on disk. An unexpected third spelling, a second occupant, or a changed recorded inode prevents recovery from overwriting the file. A directory rename remains unsupported. On APFS, an exclusive rename can park a replacement directory that has taken the original name even while the checked directory descriptor still points at the original inode.

For physical directory deletion or a case-only or Unicode-equivalent directory rename, the filesystem must check the approved parent, exact stored name and expected directory identity inside the same operation that mutates the namespace. The APFS probe moved the verified directory aside after review and installed another directory at its old name. Descriptor-relative rename and removal acted on the replacement even with the no-follow and beneath flags. A volume-object-ID removal deleted the verified directory from its new location. An occupied destination did prevent exclusive rename. The official beta3 Tools tests verify that the existing code refuses both directory rename forms, retains the directory on last-file deletion and still supports equivalent renames of regular files. [Native and editor evidence](../logs/development/beta3-p0-apfs-directory-identity/manifest.json)

The CLI `--auto-file-set` option selects the journal capacity from the exact commit pair. Pass it to both preview and apply. Pass `--allow-deep-replacements` to let automatic selection use the deep existing-file replacement journal. Add `--allow-deep-file-changes` to let automatic selection use the v10 journal for deep or large batches with additions and deletions. Retain `--allow-additions` and `--allow-deletions` for the operations to be authorized. Use the same flags for preview and confirmation. Separate flags control shallow nested paths, additions, deletions and mode changes.

Add `--preview` to any new apply command, including the file-count and path options below. It reports the exact branch and tracker IDs, operations and Git modes. Preview checks that each affected path agrees with the old Git tree and that proposed additions have no local file. It leaves unrelated edits in place and refuses active journals, locks, path aliases and staged changes. It creates no owner file, lockfile or journal and performs no fetch.

Preview records the state it observed. Apply rechecks that state independently and is a separate command with the same IDs and options. For a preview-and-confirm workflow, pass the reported `plan_sha256` back to apply as `--expect-plan PLAN_SHA256`. The ID binds the exact options, linked checkout and administration identities, refs, index, affected file identities and contents, and verified absences. A replaced file with identical bytes or a different worktree requires a new preview. Unrelated, unstaged edits stay outside the plan. Apply checks the plan before preparing a journal and rechecks the selected paths before making the journal available for writes. A rename appears as a deletion and an addition. New Pull preview is separate from inspecting or resuming an existing transaction.

```sh
python3 parity/linked_pull_preview.py
python3 parity/linked_pull_confirmed_preview.py
```

## Apply two to four files explicitly

Every selected root path must have a unique exact spelling in the checkout and in both recorded Git trees. An unchanged case-folded or Unicode-equivalent Git sibling can be hidden by the working filesystem. The writer and recovery checks refuse an ambiguous target before applying or copying it.

Add `--multi-file` to the same apply command when the incoming commit changes two to four existing ordinary files at the checkout root. The writer validates the whole Git diff, file modes, distinct canonical paths and inodes, and the original index. Use the nested-path option below for existing files in subdirectories. Use the explicitly authorized addition and deletion options below for other file changes. Alias spellings are refused.

The v2 journal records each path and its two inode fingerprints in exchange order. It can identify each verified file exchanged before interruption. After an unpublished interruption, resume the remaining ordered exchanges or roll back the verified prefix in reverse order. After publication, finalize the whole journal. History keeps all parked files and the original index. Add `--file ROOT_FILENAME` to live or historical copy-out to select one retained file. The default apply and the existing v1 archive commands keep the single-file format.

```sh
python3 parity/linked_pull_multi.py
```

## Apply existing files in subdirectories explicitly

Pass `--allow-nested-paths` on the initial apply to replace existing ordinary files under up to three directories. The usual file-count option selects the number of replacements. A single transaction can mix root and nested files. The filename options also apply to each component. The writer refuses symlinks, nested Git checkouts, alias spellings, and parent directories that are group- or world-writable. It binds each affected parent directory identity in the v5 journal. Resume, rollback and finalization recheck those identities. Use a matching version of the recovery tools.

The owning directory and original file inodes are preserved through interruptions and exchanges. A bounded Git object proof includes each affected subtree, so sealed copy-out can keep relative paths in a ZIP even after Git prunes the commits. The manifest and object-proof size limits still apply. Additions and directory renames require a different workflow.

```sh
python3 parity/linked_pull_nested.py
```

## Apply tracked deletions explicitly

Pass `--allow-deletions` on the initial apply to remove existing ordinary files identified by the incoming Git tree. This can be combined with the existing file-count and filename options. Nested removals additionally require `--allow-nested-paths` and every ancestor directory must remain in the incoming Git tree.

The v6 journal records the absent incoming file as an empty slot. The writer moves each original inode into the private journal, and rollback moves it back only when the destination is absent. A new user file or alias prevents recovery from overwriting the live path. Published archives retain the original bytes, including late writes through an old descriptor. A rolled-back deletion has no incoming file to export. Matching recovery tools support inspection, individual copies, and multi-file ZIP recovery after the affected Git objects have been pruned.

```sh
python3 parity/linked_pull_deletions.py
```

## Apply new files and bounded renames explicitly

Use `--allow-additions` on the initial apply to install an incoming regular file only at an absent checkout path. The transaction can combine additions, replacements and opted-in deletions. A rename between distinct, non-aliased spellings is represented as a deletion and an addition and requires both `--allow-deletions` and `--allow-additions`. Nested paths additionally require `--allow-nested-paths` and owned parent directories that already exist on disk and in both Git trees. Case-folded or Unicode-equivalent renames, newly created directories, and symlink additions are refused.

The v7 journal records the missing original as an empty slot. Checkout publication uses an exclusive rename. Rollback parks the exact installed inode only after confirming its recorded identity and contents. A local file at the proposed destination, including an edit to a file installed by an interrupted Pull, causes a refusal and stays at its live path. The archive exports only actual retained inodes. A published transaction with only additions has no original file to export. A rolled-back addition retains the incoming inode. Use matching recovery tools for v7 journals.

```sh
python3 parity/linked_pull_additions.py
```

## Apply existing UTF-8 root paths explicitly

Use `--allow-utf8-paths` on the initial apply for root names with non-ASCII letters, numbers, combining marks or spaces. Names must begin with a letter or number, contain only those characters and the punctuation `._-`, and fit within 128 UTF-8 bytes. Trailing spaces are refused. The literal checkout and both Git trees must use the same exact spelling, with no equivalent sibling under case folding and Unicode normalization. Pattern punctuation, nested paths and non-ordinary files remain outside this workflow. Recovery and ZIP copy preserve the exact original name. Use the matching recovery tools for these journals.

```sh
python3 parity/linked_pull_unicode.py
```

## Apply literal punctuation and symbols explicitly

Use `--allow-literal-root-names` on the initial apply for existing root names that contain allowed punctuation or symbols, including brackets, wildcards and emoji. The option also accepts the UTF-8 names described above. The writer and recovery use literal Git paths for every selected file. An unrelated file that would match the same pattern stays unchanged. Names still start with a letter or number and fit within 128 UTF-8 bytes. Separators, volume qualifiers, controls, and Git checkout attributes remain unsupported. ZIP recovery stores the exact names as recorded, subject to the destination filesystem when later unpacked.

```sh
python3 parity/linked_pull_literal_names.py
```

## Apply executable-bit changes explicitly

Add `--allow-git-mode-change` to the initial apply command, alongside the file-count option when needed, to accept changes between Git modes `100644` and `100755`. Both commits must still contain the same existing ordinary paths. Mode-only changes and mode changes with modified contents are allowed. The writer checks that the original executable bit agrees with the old Git tree and adjusts only executable permissions. An existing private file remains private. Resume, rollback, finalization and archive export use the original and incoming modes recorded in the journal.

```sh
python3 parity/linked_pull_modes.py
```

## Apply five to eight existing root files explicitly

Use `--wide-file-set` in the same apply command to opt in to five to eight replacements. This uses a v3 journal and enforces the same ownership, file kind, Git mode, per-file size, index and ref checks as v2. The existing single-file and two-to-four-file modes retain their limits. This mode refuses nine or more files. For nine to 32 replacements, opt in with `--extended-file-set`. It records a v4 journal and uses the same file, index, reference, and archive checks. The 1 MiB limit on each file and the 16 KiB manifest limit apply. The earlier modes keep their existing bounds. In these modes, additions and deletions need separate opt-ins. Checkout aliases are refused.

The v3 journal supports the same `--resume`, rollback, finalize, retire, and selected file copy-out operations. If the retired archive has a bounded Git object proof, copy-out also works after Git prunes the objects. Upgrade recovery tools before using v3.

```sh
python3 parity/linked_pull_wide.py
```

## Retry an interrupted preparation

If the writer exits before the pending journal is published, retry the original apply command after its owner process exits. A new attempt uses a fresh private directory. Prior preparation files remain intact, and a late Git process from the old attempt still writes only to its original directory. A published pending journal, terminal archive, live owner, or Git lock retains its normal gate.

```sh
python3 parity/linked_pull_preparation.py
```

## Apply 33 to 64 existing root files explicitly

Use `--large-file-set` for a fast-forward that replaces 33 to 64 ordinary root files. It uses a v8 journal, the same recorded index, ref and ownership rules, and a 64 KiB ceiling for the manifest. The old and incoming tracked file bytes together must stay within 16 MiB, with the same 1 MiB limit per file. This mode is limited to root-file replacements. Existing modes retain their previous limits.

Preview and confirmed apply use the same options. Routine resume, rollback, finalization and historical ZIP copy continue to use the original expected commit IDs. Use matching recovery tools for v8 journals.

```sh
python3 parity/linked_pull_large.py
```

## Replace up to 64 files inside existing directory trees

Use `--deep-file-set` on the initial command to replace one to 64 ordinary tracked files under up to eight existing parent directories. The v9 journal records each parent directory's identity. Both Git trees and the worktree must match the exact path spellings. Directory creation, additions, deletions and nested repositories are refused. The existing path and executable-bit grants still apply.

The file size cap is 1 MiB per version and 16 MiB over all old and new file bytes. The raw change list and the recovery manifest each have a 64 KiB cap. Preview with the same mode and grants, then pass `--expect-plan` from that preview. On interruption use the normal resume, rollback or finalize commands. They use the saved journal and its parent identities. Retired journals can still be bundled after Git object pruning when their saved object proof fits its own budget.

```sh
python3 linked_pull_apply.py /absolute/linked/checkout \
  --tracker refs/remotes/origin/main --expect-old "$OLD" --expect-incoming "$NEW" \
  --deep-file-set --preview
python3 parity/linked_pull_large.py --deep
```

### Add and delete files within existing parent directories

The v10 journal retains the same depth and file limits for opted-in additions and deletions. Each affected parent must exist with the same spelling in both commit trees and have a stable identity in the checkout. The combined byte budget includes the original bytes of deleted files and the incoming bytes of added files. A local file at an addition target or a later edit to an installed file prevents an overwrite during apply or recovery.

```sh
python3 linked_pull_apply.py /absolute/linked/checkout \
  --tracker refs/remotes/origin/main --expect-old "$OLD" --expect-incoming "$NEW" \
  --auto-file-set --allow-deep-replacements --allow-deep-file-changes \
  --allow-additions --allow-deletions --preview
python3 parity/linked_pull_deep_changes.py
```

With the explicitly enabled v12 larger file set, a parent tree can be absent from one commit if every changed leaf below it is absent on that side. Git tree spelling and the absence of aliases are verified against both live and archived objects. Every affected checkout directory must already exist with exact spelling and stable identity. Pull can add the first tracked file or remove the last one while preserving that directory and any unrelated entries. The larger set also accepts a leading underscore in each file or directory component. Resume, rollback, and archive inspection use the same spelling and identity checks.

```sh
python3 parity/linked_pull_parent_absence.py
```

## Resume an unpublished apply

Use the same project, tracker, expected commit IDs, and two local grants as the original apply. Select `--resume` to continue an existing pending journal for one file or a multi-file set. Omit `--multi-file` and `--wide-file-set` when resuming. The journal already records the original mode and file count.

```sh
python3 linked_pull_apply.py "$GODOT_KOTLIN_VCS_WRITABLE_ROOT" \
  --tracker refs/remotes/origin/feature --expect-old CURRENT_FULL_COMMIT_ID \
  --expect-incoming INCOMING_FULL_COMMIT_ID --resume
```

The branch must still point to the expected old commit, and the tracker must point to the expected incoming commit. The journal must describe the current prefix of exchanged files and both Git indexes. A partial exchange requires the index lock already owned by that journal. Resume retains both inodes for every file and publishes only after the entire new index and worktree match the intent. If interrupted again, repeat the same command. An already-published pending journal uses the finalizer below. Divergent refs, uncertain ownership, and edits to either side of an unpublished swap require inspection.

The root-file transaction still limits writes to replacements of existing regular files. An exclusive APFS rename alone accepts a source directory that replaced a file, so additions, deletions, renames, and nested paths remain outside this workflow.

```sh
python3 parity/linked_pull_resume.py
```

## Roll back an interrupted apply

Use the same two exact local grants as for apply. Supply the two original expected commit IDs.

```sh
python3 linked_pull_rollback.py "$GODOT_KOTLIN_VCS_WRITABLE_ROOT" \
  --expect-old CURRENT_FULL_COMMIT_ID \
  --expect-incoming INCOMING_FULL_COMMIT_ID
python3 linked_pull_recovery.py "$GODOT_KOTLIN_VCS_WRITABLE_ROOT" --slot rolled-back
```

Rollback requires the old commit on the linked branch and the incoming commit on the recorded tracker. It verifies the file and index inodes, digests, Git tree contents and index lock ownership under Git's verify-only branch, tracker and HEAD locks. A successful rollback restores the original file and index inodes and retains the displaced incoming inodes in the rolled-back archive. The branch, tracker and reflogs stay unchanged. If the rollback itself is interrupted, repeat the same command and commit IDs after the process exits. The command recognizes completed rollback or continues from the remaining verified slot orientation.

Use `--slot rolled-back --copy-directory` to save the retained incoming file to a private directory outside Git. If an editor wrote to that inode through an old descriptor after rollback, the copy includes those bytes and reports `retained_incoming_bytes_changed`. Foreign bytes or locks detected during rollback leave the journal available for inspection. Use the finalizer below for a verified published journal. Divergent refs require inspection.

```sh
python3 parity/linked_pull_rollback.py
```

## Copy parked original files from a pending journal

In the editor, use **Inspect Linked Git Pull Recovery** and select **Pending original files**. Then choose **Export Inspected Linked Pull Archive** and an existing private directory outside Git. The dialog lists only original files whose parked inodes can still be verified. ZIP export is offered when all original inodes are present and the archive has multiple files or a nested path. The export checks the inspected journal ID again and leaves the pending transaction in place.

When current Git refs and slots no longer establish whether a Pull can finish, use a pending journal to find original files that still have their recorded inodes. This operation verifies the original Git commits, file digests, path set, journal and owner. It checks which recorded original inodes are still parked and reports how many paths the full journal contains. It preserves late writes through an open descriptor.

```sh
python3 linked_pull_recovery.py /absolute/path/to/linked-worktree --pending-preimages
python3 linked_pull_recovery.py /absolute/path/to/linked-worktree --pending-preimages \
  --file EXACT_RECORDED_NAME --copy-directory /absolute/private-directory
```

Pass the inspected `operation_id` back as `--expect-operation-id ID` to require the same journal. If the original index inode is parked in the pending journal, the editor also offers **Retained Git index**. In the CLI use `--copy-index` together with the inspected operation ID and private destination. The copy contains the verified parked index bytes and their checksum. Before the index exchange, the pending journal's incoming index is ineligible.

Use `--bundle` with a destination if every original in a multi-file journal is verified. An interrupted prefix can still expose individual original files with `--file`. The output leaves the journal pending and the Git index, refs and working files in place. If a recovery writer holds the owner lock, the command reports busy. If Git pruned either recorded object, a new journal can use the bounded proof stored before publication. The same proof supports sealed slots before retirement. The status includes `object_proof: archived` after verification. Older or oversized journals need live Git objects. Mismatched inodes, invalid proof and an existing output cause refusal.

## Finalize a published pending journal

In the editor, select **Pending status** under **Inspect Linked Git Pull Recovery**. If the report verifies that the pending journal is published, the **Recover Inspected Pending Pull** menu offers **Finalize the published fast-forward**. Keep `linked_pull_finalize.py` beside the other trusted commands. The action checks the inspected journal ID and both exact local path grants. It seals the archive without refreshing or rewriting open script buffers, working files, or the active index.

On the command line, use the same two path grants and the original expected commit IDs. Add `--expect-operation-id` with the ID from `--slot pending --identify-operation` to bind the command to the inspected journal.

```sh
python3 linked_pull_finalize.py "$GODOT_KOTLIN_VCS_WRITABLE_ROOT" \
  --expect-old CURRENT_FULL_COMMIT_ID \
  --expect-incoming INCOMING_FULL_COMMIT_ID
```

The finalizer matches the current branch and tracker to the incoming commit, verifies both indexes against their Git trees, and checks the active file and parked inodes under verify-only Git locks. It returns the index lock owned by the journal and seals the existing archive without changing the active file, index, refs, or reflogs. Late writes on the verified parked original inode stay with that inode. Finalization refuses a changed active file, foreign lock, divergent ref, or uncertain archive identity.

If only the tracker fast-forwarded before a receipt was written, pass its exact current commit as `--expect-tracker ADVANCED_FULL_COMMIT_ID` along with the two original commit IDs. In the editor, inspect **Pending status** and confirm **Finalize the published fast-forward**. The confirmation displays the verified tracker commit and the editor passes that exact ID to the finalizer. The linked branch must still be at the originally published commit. The finalizer verifies the new tracker as a descendant and locks that exact ref for verification. It rechecks both indexes and the published file slots before writing a settlement receipt. A rewind, divergent tracker, changed linked branch, symbolic tracker, or unrelated lock requires inspection. Once sealed, use `--sealed-slot completed` to inspect or copy the archived files independently of the live refs.

If the operation wrote its completed settlement receipt and stopped before moving the journal, use the archive-only mode after the branch or tracker changes.

```sh
python3 linked_pull_finalize.py "$GODOT_KOTLIN_VCS_WRITABLE_ROOT" \
  --expect-old "$OLD" --expect-incoming "$INCOMING" --archive-settled
```

This mode requires the same explicit write and switch grants. It verifies the completed receipt, recorded Git objects or their saved proof, and retained file and index identities. It moves the existing journal to the completed slot without changing the current files, index, refs, or reflogs. The receipt and the original inodes follow the journal, including late writes on a retained inode. Repeating the command returns the same archive ID once the completed slot is verified. New writers and finalizers persist the receipt before releasing their verified index lock. The archive-only command requires the index lock to be absent by default. If the process stopped after persisting the receipt and before releasing its own lock, add `--release-journal-index-lock` to `--archive-settled`. This releases the pending journal's exact hard-linked lock after verifying the receipt, journal and retained inodes. Current checkout files, the index and refs are preserved, including subsequent edits and ref changes. A different lock, a mismatched owner, a missing receipt, or another Git operation prevents release. Use the same command again if interrupted after release. If a later change makes normal finalization refuse, the verified receipt remains with the parked inodes. An older journal or one interrupted before writing the receipt requires the normal finalizer and its live checkout checks. Foreign locks, conflicting journals and uncertain archive identities require inspection.

If the branch or tracker moved, inspect **Pending publication receipt** in the editor. The **Recover Inspected Pending Pull** action can then archive a verified publication or settlement receipt. The dialog states whether it will release the journal's own index lock. It leaves current refs, the active index and working files in place. If the publication receipt is absent, the editor can offer **Archive the publication verified by Git reflogs**. The checked-out branch and linked worktree HEAD reflogs must each contain one exact old-to-new transition with this journal's operation ID. Both logs must have canonical names, owned ordinary files and a readable snapshot of at most 1 MiB each. Missing, pruned, mismatched or duplicated entries, invalid receipts and foreign index locks prevent the action.

Use `linked_pull_recovery.py PROJECT --pending-publication` for the same read-only verification on the command line. It returns the exact operation ID and whether the lock belongs to the journal.

The apply command also persists a separate publication receipt immediately after Git acknowledges the ref commit. If it stopped before the settlement receipt was written, `--archive-published` can verify the acknowledgement and seal the original files even after the branch, tracker or live files have changed. Add `--release-journal-index-lock` only to remove the exact pending journal's owned lock. This workflow neither restores nor rewrites the checkout, index, refs or reflogs. If the process stopped before persisting the acknowledged commit, the two exact reflog entries can prove the same operation. This applies to Pulls that recorded the operation ID in the Git ref update. When neither proof exists, use the live finalizer if its checks still hold or inspect the retained files manually.

Repeat the same command after an interruption. A verified completed archive returns its existing archive ID. Retire that ID to free the slot for the next apply.

```sh
python3 parity/linked_pull_finalize.py
python3 parity/linked_pull_settled_lock.py
python3 parity/linked_pull_publication.py
```

## Retire a settled archive and apply again

Use the same two exact local grants as for apply. Choose `completed` for a successful apply or `rolled-back` for a completed rollback. Preview the archive identity, then pass that identity to retire exactly that journal.

```sh
python3 linked_pull_retire.py "$GODOT_KOTLIN_VCS_WRITABLE_ROOT" \
  --slot completed --expect-old CURRENT_FULL_COMMIT_ID \
  --expect-incoming INCOMING_FULL_COMMIT_ID --preview
python3 linked_pull_retire.py "$GODOT_KOTLIN_VCS_WRITABLE_ROOT" \
  --slot completed --expect-old CURRENT_FULL_COMMIT_ID \
  --expect-incoming INCOMING_FULL_COMMIT_ID --archive-id RETURNED_ARCHIVE_ID
python3 linked_pull_recovery.py "$GODOT_KOTLIN_VCS_WRITABLE_ROOT" \
  --archive RETURNED_ARCHIVE_ID --copy-directory /absolute/private-directory
```

Retirement moves the private archive directory and its existing inodes into Git-admin history. The active checkout, index, refs, and reflogs stay intact. The terminal slot becomes available for the next apply. If retirement is interrupted, rerun the command with the same archive ID. A verified previously retired entry returns success and leaves any newer active archive in place.

Historical inspection checks the linked registration, archive identity, and recorded commit pair independently of the current branch or tracker. It records whether the saved file or index bytes changed on the same inode. A copy includes late writes through an existing file descriptor, reports its hash, and refuses an existing destination. Histories remain in the linked worktree's Git administration directory. Retirement also stores a private, bounded copy of the two Git commit and root-tree objects and their affected blobs. When Git has pruned a recorded commit, inspection verifies the archived object IDs, exact changed paths, and original blob digests before copying the retained inode. The response reports `object_proof: archived`. Bytes saved late through that inode remain available and are reported as edited.

The proof bounds each commit, tree and affected blob at 1 MiB. Older proofless histories and histories with oversized commits or trees continue to use live Git objects. Previously created archives without a settlement receipt can be retired while their active slots and refs still establish the recorded outcome.

```sh
python3 parity/linked_pull_retire.py
python3 parity/linked_pull_history_gc.py
```

## Find an archived transaction

If the retirement response is missing or the archive ID is unknown, list the
recorded transactions without write grants.

```sh
python3 linked_pull_recovery.py /absolute/path/to/linked-worktree --list-history
```

The list is ordered by archive ID and shows each verified receipt's slot, branch,
commits and filenames. A missing history returns an empty list. Discovery checks
the linked registration, history registry, journal identity and settlement
receipt. Use the returned exact ID with `--archive` to verify retained bytes and
Git object proof before copying. Discovery takes a shared owner lock when history
exists and returns busy for an active retire operation. Invalid entries or more
than 128 entries cause refusal. An exact archive ID still supports direct
inspection in a larger history.

```sh
python3 parity/linked_pull_history_list.py
```

## Copy a complete retired multi-file transaction

After retirement, request one ZIP containing every retained root file in a v2 or v3 archive.

```sh
python3 linked_pull_recovery.py /absolute/path/to/linked-worktree \
  --archive RETURNED_ARCHIVE_ID --bundle --copy-directory /absolute/private-directory
```

The destination must exist with mode `0700` outside any Git checkout. The command
publishes a single `godot-kotlin-retained-files.zip` atomically and refuses to replace
an existing file. The ZIP contains the verified root filenames and bytes with their
retained file modes. The command outputs the ZIP SHA-256, each file's SHA-256, and
whether each file's current bytes or fingerprint differs from the archived record.
An editor save already made through a descriptor to a parked file is included.
Later outside writes remain on the parked file. This uses the existing proof and
size limits and works after Git prunes a commit when an archived proof is present.
A single-file archive can still use the original binary copy command.

```sh
python3 parity/linked_pull_bundle.py
```

### Restore a missing structural slot before exchanging the retained slot

When one or more recorded files or directories are absent and independent slots still have the opposite recorded layouts, choose the corresponding **Recover Missing** action and confirm each missing slot. The editor reports the remaining files and directories. Once they have been restored, review and confirm each remaining replacement using **Complete Interrupted Submodule File** or the matching restore action.

Each confirmation checks the retained slots again. If one ordinary file is missing from an existing non-root directory, recover it after the absent structural slots and before starting any exchange. The file must occur in both recorded trees, and another present recorded file must witness the exact directory. Extra directory entries, unverified parents and changed retained layouts cause refusal. [Single slot evidence](../logs/development/beta3-p0-submodule-absent-opposite-slot/manifest.json) · [Multiple opposite slots](../logs/development/beta3-p0-submodule-multiple-opposite-slots/manifest.json) · [Multiple missing slots](../logs/development/beta3-p0-submodule-multiple-missing-slots/manifest.json) · [Ordinary file evidence](../logs/development/beta3-p0-submodule-trusted-ordinary-leaf/manifest.json)

### Recover files while preserving a split index

The **Export Mixed Recorded Submodule Files** action can inspect the primary and its active split shard in private Git storage. The confirmation token uses the index and shard identities, and the ZIP manifest records the shard digest. An index or shard replaced after preview, even with identical bytes, prevents publishing the archive. Hidden and foreign staged entries also prevent export. The underlying worktree, index and references retain their bytes. [Native Tools evidence](../logs/development/beta3-p0-submodule-split-snapshot-export/manifest.json)

The bounded submodule file and structural actions can read a split index. The current index and its active shared shard are resolved in a private Git directory. Before applying a confirmed action, the tool verifies the live files against the reviewed identities and checksums. A damaged or replaced shard causes refusal. Confirmed file recovery preserves both index files. [Headless menu evidence](../logs/development/beta3-p0-submodule-split-index/manifest.json)

### Recreate a missing deterministic shared index

The receipt helper can recreate an absent `sharedindex.*` when the intact primary split index references the exact content hash of a deterministic stage-zero index from the recorded original or target tree. Git first resolves the existing primary against a privately generated candidate. The tool checks both recorded trees and verifies the resolved staged rows and flags. The command then creates just the missing shard under the ordinary index and HEAD locks. It preserves the primary index inode and bytes, worktree, references, reflogs, receipt and any other shard. Existing files at the required name stay in place.

With the usual exact write and switch grants, open **Project > Tools > Recover Missing Submodule Shared Index**. Check the shard name, SHA-256, number of staged entries and recovery receipt, then confirm **Restore Shared Index**.

For command-line recovery, obtain the `index` confirmation value from `python3 -B submodule_step_receipt.py PROJECT --inspect-missing-shared-index RECEIPT`, then run `python3 -B submodule_step_receipt.py PROJECT --recover-shared-index RECEIPT TOKEN`. The preview includes the exact shard name, SHA-256 and resolved stage count. An unverified delta, an occupied shard name, a changed primary or a competing index lock prevents publication. [Git recovery proof](../logs/development/beta3-p0-submodule-reconstruct-shared-index/manifest.json)

For a shard that Git created with file stat metadata, choose **Project > Tools > Restore Submodule Shared Index from Backup** and enter the exact path of its original backup. Keep the `sharedindex.<Git checksum>` filename in an owned `0700` backup directory outside the project. The tool verifies the Git checksum, the primary index's reference to it, and all flags and stage-zero entries of the backup and resolved index against the recorded original and target trees. The second dialog binds the backup's identity and the same recovery receipt. Canceling or replacing the backup before confirmation leaves the Git index unchanged. The successful action copies only the verified shard and keeps the backup, primary index, refs, worktree and receipt in place. The command-line preview and confirmation accept the same `--shared-index-backup /absolute/path/to/sharedindex.…` option. [Beta3 exact backup evidence](../logs/development/beta3-p0-submodule-shared-index-backup/manifest.json)

### Repair verified mixed staging against the current shared shard

The mixed-index repair menu can use Git to generate a new split delta against the existing checked shared shard. It publishes only the verified index under the normal index lock. Worktree files, the detached HEAD, and the shared shard's name, inode and bytes are preserved. Git reads can refresh the shared shard's modification time. If the result needs a new shard, or the index, shard or lock changed after review, recovery refuses. [Headless editor and lock evidence](../logs/development/beta3-p0-submodule-split-index-repair/manifest.json)

The target-index completion and original-index restoration actions also reuse the existing checked shard when detached HEAD and the full working tree already match the recovery destination. Each publishes the verified main index and preserves the shared shard's name, bytes and inode. [Headless menu evidence](../logs/development/beta3-p0-submodule-complete-split-index/manifest.json)

If the working tree already matches the target and detached HEAD still points to the original commit, **Finish Target Index** also preserves the active split shard. **Finish Checkout** can then advance detached HEAD and its reflog, verifying the existing index and shard. Shard and index replacement after preview, and a caller-held index lock, prevent the ref update. [Headless menu evidence](../logs/development/beta3-p0-submodule-forward-split-continuation/manifest.json)

In the reverse direction, **Restore Original Index** can rebuild the primary against the active target shard when that shard represents the complete recorded target tree. **Rewind Checkout** reconstructs the canonical raw index independently and compares the complete byte sequence before moving detached HEAD and its reflog. The recorded original index is also accepted when it verifies. A stage-equivalent index with different bytes or an unverified base shard prevents the ref update. [Headless menu evidence](../logs/development/beta3-p0-submodule-reverse-split-continuation/manifest.json)

### 恢复完全缺失的结构祖先

目标目录路径可以包含缺失的上层目录。目录恢复先锁定最近已存在的祖先，验证待建目录内所需的每个路径都来自已记录的结构替换，并按整棵子树提交。随后从菜单继续交换仍保留旧布局的独立路径。回滚可以按同样步骤执行。确认后出现的新目录、陌生内容、无法核验的无关路径以及尝试单独恢复缺失祖先下的文件都会被拒绝。[菜单验收](../logs/development/beta3-p0-submodule-missing-structural-parent/manifest.json)

同一个缺失祖先下的两个结构槽也可一起恢复。实际菜单通过正向目录形状、反向文件形状、迟到占用及上层目录 inode 更换，并复验普通目录和散文件恢复。[专项证据](../logs/development/beta3-p0-submodule-shared-structural-ancestor/manifest.json)

结构恢复与异侧交换之间，可逐个恢复多处普通文件。每一处都需要同目录内一个可通过原树和目标树核验的已跟踪文件作为见证。每次确认检查父目录身份。真实菜单通过两个文件分属不同父目录的正反向流程，并验证缺少见证及迟到替换的拒绝。 [验收](../logs/development/beta3-p0-submodule-two-witnessed-files/manifest.json)

结构槽恢复后，现存父目录内有可核验的跟踪见证时，可以恢复独立缺失的普通子目录。其完整路径集合须在正反两树一致。正反向三次菜单操作通过，缺见证、单侧路径或迟到占位均拒绝。[验收](../logs/development/beta3-p0-submodule-witnessed-independent-directory/manifest.json)

混合暂存恢复支持依次发布缺失结构文件、独立缺失普通目录和有见证的普通文件，再单独确认异侧结构交换。官方 beta3 正反向八次菜单操作通过，缺少见证或确认后占位均拒绝。[验收](../logs/development/beta3-p0-submodule-file-directory-prerequisites/manifest.json)

如果缺失的结构祖先还包含普通文件，只有正反两树的普通路径集合完全一致、现存父目录有已核验见证时，才能与结构槽一起发布。原有证据仍约束文件数量、字节和路径。 [菜单验收](../logs/development/beta3-p0-submodule-ancestor-ordinary-leaves/manifest.json)

现存目标结构目录可先恢复内部缺失的文件或完整子树，再单独交换另一处旧布局。每个现存结构目录须至少留有一个已核验跟踪文件。若两处独立目录各有缺失文件，重复确认逐个恢复，再单独交换异侧结构。[两处目录菜单验收](../logs/development/beta3-p0-submodule-verified-partial-pair/manifest.json)。同一记录包含一处整体缺失的结构文件时，文件菜单先恢复该结构文件，再逐个恢复可核验目录的缺失文件。[整文件及局部缺失验收](../logs/development/beta3-p0-submodule-whole-file-partial-pair/manifest.json)。若另有同父目录证据完备的普通目录及普通文件缺失，先逐个完成结构文件，再确认普通目录、散文件和最后的异侧结构。[五步菜单验收](../logs/development/beta3-p0-submodule-partial-and-ordinary/manifest.json)当前可见目录和异侧内容均复核，额外空目录和迟到用户占用会拒绝。 [菜单验收](../logs/development/beta3-p0-submodule-verified-partial-layout/manifest.json)

The mixed-staging directory recovery action can also restore the recorded whole structural directory while a separate, already verified destination directory lacks a tracked leaf and a third slot still contains the other recorded side. Confirm the whole directory first, the witnessed leaf next, and the exchange last. Each action rechecks the captured paths and preserves the existing index, references, reflogs and receipt. A foreign directory or a newly created user file prevents publication. [Beta3 menu evidence](../logs/development/beta3-p0-submodule-whole-directory-partial/manifest.json)
