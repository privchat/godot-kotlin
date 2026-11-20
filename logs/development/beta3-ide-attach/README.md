# Godot beta3 headless IDE attachment

The probe used the macOS arm64 official 4.8-beta3 editor and its existing development-signed copy, Kotlin/Native 2.4.21 debug symbols from tested commit `4fe06042`, and Xcode LLDB DAP 21.0.0. The probe launches each executable headlessly and uses the same Kotlin callback driver in both processes. It makes no signing or system settings changes.

| Target | DAP result | Godot exit |
| --- | --- | --- |
| Official signed editor | Explicit macOS attachment denial. The game then runs the callback normally. | 0 |
| Development-signed copy | Attaches by PID. The author-source breakpoint hits line 37, locals include `times=17` and `fired=false`, and step-over reaches line 38 with `fired=true`. Continue completes the callback. | 0 |

[Adapter and process results](dap-attach.log) · [Official engine](stock-engine.log) · [Development engine](development-engine.log)

From a built checkout, pass the existing development engine and its stamp. The optional `--workspace` points to a different built checkout and defaults to the checkout containing the script. Use the canonical generated-source prefix recorded in DWARF. An earlier run with a lexical `/tmp` prefix returned an unverified breakpoint because the library recorded `/private/tmp`. The probe resolves that prefix before opening the DAP session.

```sh
python3 parity/native_ide_attach.py \
  --development-engine tools/Godot-debuggable.app/Contents/MacOS/Godot \
  --development-stamp tools/Godot-debuggable.json \
  --evidence /tmp/godot-kotlin-dap-evidence
```

The existing VS Code configuration launches a development image with CodeLLDB. The headless probe covers a separate Xcode DAP attachment workflow. Using CodeLLDB or another editor's GUI to attach still needs environment-specific verification.

## Cross-language stacks

The official beta3 .NET editor ran the nested GDScript, C# and Kotlin callback chain with five GDScript, nine C# and two Kotlin frames. User frames were ordered within each language. Kotlin exposed both invocations' locals and the Kotlin stack was empty after unwind. The two C# user frames exposed zero locals through the engine capture API. [Official .NET mixed-stack engine run](../beta3-next-parity/combined/csharp-reference-mixed-debugger.log)

`ScriptServer::capture_script_backtraces` returns one trace per registered language in registration order. `ScriptBacktrace` exposes frame coordinates and variables within one language, without a shared ordinal for merging separate traces. [ScriptServer capture](https://github.com/godotengine/godot/blob/c51ff06e8836a70ea905701c081bf94124dcd6ce/core/object/script_language.cpp#L565-L581) · [ScriptBacktrace bindings](https://github.com/godotengine/godot/blob/c51ff06e8836a70ea905701c081bf94124dcd6ce/core/object/script_backtrace.cpp#L53-L74)

The native remote debugger reads the stack and variables from the active break language. Its Errors route selects the first nonempty language stack. A chronological merge requires a common engine stack or ordering metadata from all participating languages. The optional patched Errors view groups languages separately. [Active break language](https://github.com/godotengine/godot/blob/c51ff06e8836a70ea905701c081bf94124dcd6ce/core/debugger/remote_debugger.cpp#L420-L426) · [Remote stack and locals](https://github.com/godotengine/godot/blob/c51ff06e8836a70ea905701c081bf94124dcd6ce/core/debugger/remote_debugger.cpp#L483-L520) · [Errors routing](https://github.com/godotengine/godot/blob/c51ff06e8836a70ea905701c081bf94124dcd6ce/core/debugger/remote_debugger.cpp#L113-L129)
