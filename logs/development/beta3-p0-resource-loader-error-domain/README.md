# ResourceFormatLoader status and ownership

The official macOS arm64 beta3 editor was exercised through the public threaded request, status and get APIs, with subthreads both disabled and enabled. Stock Kotlin exposed several invalid results as LOADED with no Resource. This includes both signs of 2^32, zero, NIL, non-Resource objects, floating point and text. A supported typed GodotError boxed in Any previously failed dispatch. An out-of-range integer remained visible to the caller as a raw error code.

The candidate accepts an actual live Resource or a non-OK Godot error. Other results become FAILED before native narrowing. The genuine error status, valid resource, alternate loader fallback, ordinary unguarded method return, registry references and teardown all pass. The two shared status rows and workflow marker match the official .NET reference. The reference drives supported results. The Kotlin-specific invalid inputs are checked separately.

Run the new and existing checks from the repository root after the locked build.

```sh
python3 -B -c 'import dev; dev.verify_resource_loader_error_domain(); dev.run_scene("resource_virtuals_probe", "resource-loader-error-domain-existing", expected="RESOURCE_VIRTUALS_RESULT failures=0", error_lines=0)'
```

For the .NET comparison use the checked-in C# fixture and its runner from the repository root, passing this evidence directory and the official archive location. Use a fresh writable copy of the evidence directory for the driver's build products.
