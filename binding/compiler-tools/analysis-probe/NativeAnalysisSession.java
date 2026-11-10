import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Properties;
import kotlin.Unit;
import org.jetbrains.kotlin.analysis.api.projectStructure.KaSourceModule;
import org.jetbrains.kotlin.analysis.api.standalone.StandaloneAnalysisAPISessionBuilderKt;
import org.jetbrains.kotlin.analysis.project.structure.builder.KaLibraryModuleBuilderKt;
import org.jetbrains.kotlin.analysis.project.structure.builder.KaSourceModuleBuilderKt;
import org.jetbrains.kotlin.com.intellij.openapi.Disposable;
import org.jetbrains.kotlin.com.intellij.openapi.util.Disposer;
import org.jetbrains.kotlin.platform.konan.NativePlatforms;
import org.jetbrains.kotlin.psi.KtFile;

record NativeAnalysisSession(Disposable disposable, KtFile file, List<KtFile> files) implements AutoCloseable {
    static NativeAnalysisSession open(Path source, Path konanHome, Path bindingBuild, boolean withBinding) throws Exception {
        return open(source, List.of(), konanHome, bindingBuild, withBinding);
    }

    static NativeAnalysisSession open(Path source, List<Path> additionalSources, Path konanHome, Path bindingBuild,
                                      boolean withBinding) throws Exception {
        Path konan = konanHome.resolve("klib");
        Path nativeBuild = bindingBuild.resolve("classes/kotlin/macosArm64/main");
        var availableLibraries = List.of(
                konan.resolve("common/stdlib"),
                konan.resolve("platform/macos_arm64/org.jetbrains.kotlin.native.platform.posix"),
                nativeBuild.resolve("cinterop/godot-kotlin-binding-cinterop-godot"),
                nativeBuild.resolve("klib/godot-kotlin-binding")
        );
        var libraries = withBinding ? availableLibraries : availableLibraries.subList(0, 2);
        for (Path library : libraries) {
            var metadata = new Properties();
            try (var manifest = Files.newBufferedReader(library.resolve("default/manifest"))) {
                metadata.load(manifest);
            }
            if (!"NATIVE".equals(metadata.getProperty("builtins_platform"))
                    || !Arrays.asList(metadata.getProperty("native_targets", "").split(" ")).contains("macos_arm64")) {
                throw new IllegalArgumentException("not a macOS arm64 Native library " + library);
            }
            // The shipped stdlib is built by the release's bootstrap compiler.
            if (!library.equals(libraries.get(0)) && !"2.4.21".equals(metadata.getProperty("compiler_version"))) {
                throw new IllegalArgumentException("Native library was built with a different compiler " + library);
            }
        }
        var platform = NativePlatforms.INSTANCE.nativePlatformByTargetNames(List.of("macos_arm64"));
        var disposable = Disposer.newDisposable("godot-kotlin-analysis");
        try {
            var standalone = StandaloneAnalysisAPISessionBuilderKt.buildStandaloneAnalysisAPISession(
                    disposable, false, builder -> {
                        builder.buildKtModuleProvider(modules -> {
                            modules.setPlatform(platform);
                            var binary = libraries.stream().map(path -> modules.addModule(
                                    KaLibraryModuleBuilderKt.buildKtLibraryModule(modules, library -> {
                                        library.setPlatform(platform);
                                        library.setLibraryName(path.getFileName().toString());
                                        library.addBinaryRoot(path);
                                        return Unit.INSTANCE;
                                    }))).toList();
                            modules.addModule(KaSourceModuleBuilderKt.buildKtSourceModule(modules, module -> {
                                module.setPlatform(platform);
                                module.setModuleName("probe");
                                module.addSourceRoot(source);
                                module.addSourceRoots(additionalSources);
                                binary.forEach(module::addRegularDependency);
                                return Unit.INSTANCE;
                            }));
                            return Unit.INSTANCE;
                        });
                        return Unit.INSTANCE;
                    });
            var files = standalone.getModulesWithFiles().entrySet().stream()
                    .filter(entry -> entry.getKey() instanceof KaSourceModule)
                    .flatMap(entry -> entry.getValue().stream()).map(KtFile.class::cast).toList();
            var file = files.stream().filter(psi -> psi.getVirtualFile() != null
                    && Path.of(psi.getVirtualFile().getPath()).equals(source)).findFirst().orElseThrow();
            return new NativeAnalysisSession(disposable, file, files);
        } catch (Throwable failure) {
            Disposer.dispose(disposable);
            throw failure;
        }
    }

    @Override
    public void close() {
        Disposer.dispose(disposable);
    }
}
