# Grouped bound receivers in CodeEdit

CodeEdit asked for the declaration of an aliased extension on four bound receivers: a parenthesized member path, a twice-parenthesized labelled `this`, a verified call at the start of a grouped member path, and a grouped variable at the start of a member path. Two unsaved Kotlin tabs carried the query and the competing overloads. The test checked the symbol name and exact target declaration after moving declarations in the overlay. An incompatible input, a nullable receiver and a private extension had to leave the active tab unchanged. Both files on disk had to stay byte-identical.

The original standalone Analysis API worker declined all four valid queries. Existing FIR could still find their targets. The updated worker selects all four in CodeEdit and retains the three refusals. It opens no new syntax beyond bounded parentheses around an already verified expression. Parentheses alone cannot resolve an unsupported receiver or bypass the checks for scope, receiver identity, the expected function type or diagnostics.

Run with the tools and JARs locked by the repository:

```sh
python3 parity/editor_tooling.py --analysis-api-dir /path/to/locked/jars --only kanalysisgroupedboundreceivers
python3 parity/editor_tooling.py --analysis-api-dir /path/to/locked/jars --only kanalysisboundextensionreceivers
```

See [the paired runs](result.json) for actual backend decisions, exit codes and artifact digests. These checks used the official macOS beta3 in headless mode. They do not establish real-window gesture behavior or navigation for arbitrary computed receivers.
