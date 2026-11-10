import org.jetbrains.kotlin.com.intellij.openapi.util.Disposer;
import org.jetbrains.kotlin.com.intellij.psi.util.PsiTreeUtil;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Properties;
import kotlin.Unit;
import org.jetbrains.kotlin.analysis.api.AnalyzeKt;
import org.jetbrains.kotlin.analysis.api.KaSession;
import org.jetbrains.kotlin.analysis.api.projectStructure.KaLibraryModule;
import org.jetbrains.kotlin.analysis.api.projectStructure.KaSourceModule;
import org.jetbrains.kotlin.analysis.api.resolution.KaFunctionCall;
import org.jetbrains.kotlin.analysis.api.standalone.StandaloneAnalysisAPISessionBuilderKt;
import org.jetbrains.kotlin.analysis.project.structure.builder.KaLibraryModuleBuilderKt;
import org.jetbrains.kotlin.analysis.project.structure.builder.KaSourceModuleBuilderKt;
import org.jetbrains.kotlin.platform.konan.NativePlatforms;
import org.jetbrains.kotlin.psi.KtCallExpression;
import org.jetbrains.kotlin.psi.KtFile;
import org.jetbrains.kotlin.psi.KtPsiFactory;

public final class NativeAnalysisProbe {
    private static final String SAVED = """
            package analysis.probe
            import godot.scripting.Vector2
            val overload = maxOf(1, 2)
            val godotValue = Vector2(3.0, 4.0).length()
            """;
    private static final String UNSAVED = SAVED.replace("maxOf(1, 2)", "maxOf(1.0, 2.0)");

    public static void main(String[] args) {
        try {
            run(args);
        } catch (Throwable failure) {
            failure.printStackTrace();
            System.exit(1);
        }
        // This probe owns its process. IntelliJ's shared executors outlive a disposed project.
        System.exit(0);
    }

    private static void run(String[] args) throws Exception {
        if (args.length != 4 || !List.of("binding", "without-binding").contains(args[3])) {
            throw new IllegalArgumentException(
                    "usage: NativeAnalysisProbe <work-dir> <konan-home> <binding-build> <binding|without-binding>");
        }
        boolean withBinding = args[3].equals("binding");
        Path source = Path.of(args[0]).resolve("Buffer.kt");
        Path konan = Path.of(args[1]).resolve("klib");
        Path nativeBuild = Path.of(args[2]).resolve("classes/kotlin/macosArm64/main");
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
            require("NATIVE".equals(metadata.getProperty("builtins_platform"))
                    && Arrays.asList(metadata.getProperty("native_targets", "").split(" ")).contains("macos_arm64"),
                    "not a macOS arm64 Native library " + library);
            // The shipped stdlib is built by the release's bootstrap compiler.
            require(library.equals(libraries.get(0)) || "2.4.21".equals(metadata.getProperty("compiler_version")),
                    "Native library was built with a different compiler " + library);
        }
        Files.writeString(source, SAVED);
        var platform = NativePlatforms.INSTANCE.nativePlatformByTargetNames(List.of("macos_arm64"));
        var disposable = Disposer.newDisposable("godot-kotlin-analysis-probe");
        try {
            long start = System.nanoTime();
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
                                binary.forEach(module::addRegularDependency);
                                return Unit.INSTANCE;
                            }));
                            return Unit.INSTANCE;
                        });
                        return Unit.INSTANCE;
                    });
            KtFile saved = (KtFile) standalone.getModulesWithFiles().entrySet().stream()
                    .filter(entry -> entry.getKey() instanceof KaSourceModule)
                    .findFirst().orElseThrow().getValue().get(0);
            KtFile unsaved = KtPsiFactory.Companion.contextual(saved, false, false).createFile("Buffer.kt", UNSAVED);
            require(unsaved.getText().equals(UNSAVED), "unsaved PSI text differs");
            require(!unsaved.isPhysical(), "unsaved PSI has a physical file");
            long setup = System.nanoTime();
            var savedEvidence = analyze(saved, false, withBinding);
            long cold = System.nanoTime();
            var unsavedEvidence = analyze(unsaved, true, withBinding);
            long warm = System.nanoTime();
            require(Files.readString(source).equals(SAVED), "analysis changed the disk source");
            System.out.println("KOTLIN_ANALYSIS_NATIVE mode=" + args[3] + " saved=" + savedEvidence
                    + " unsaved=" + unsavedEvidence + " disk_unchanged=true");
            System.out.printf(Locale.ROOT, "KOTLIN_ANALYSIS_TIMING setup_ms=%.1f cold_saved_ms=%.1f warm_unsaved_ms=%.1f%n",
                    (setup - start) / 1e6, (cold - setup) / 1e6, (warm - cold) / 1e6);
        } finally {
            Disposer.dispose(disposable);
        }
    }

    private static String analyze(KtFile file, boolean expectDouble, boolean withBinding) {
        return AnalyzeKt.analyze(file, session -> {
            var calls = PsiTreeUtil.findChildrenOfType(file, KtCallExpression.class);
            var overload = calls.stream().filter(call -> call.getCalleeExpression().getText().equals("maxOf"))
                    .findFirst().orElseThrow();
            var length = calls.stream().filter(call -> call.getCalleeExpression().getText().equals("length"))
                    .findFirst().orElseThrow();

            var overloadCall = resolvedCall(session, overload);
            var overloadSignature = overloadCall.getSignature();
            require(overloadSignature.getSymbol().getCallableId().asSingleFqName().asString().equals("kotlin.comparisons.maxOf"),
                    "unexpected overload symbol " + overloadSignature.getSymbol().getCallableId());
            var parameter = overloadSignature.getValueParameters().get(0).getReturnType();
            var result = session.getExpressionType(overload);
            require(expectDouble ? session.isDoubleType(parameter) && session.isDoubleType(result)
                    : session.isIntType(parameter) && session.isIntType(result), "unexpected overload signature");
            require(session.getContainingModule(overloadSignature.getSymbol()) instanceof KaLibraryModule stdlib
                    && stdlib.getLibraryName().equals("stdlib"), "overload was not loaded from the Native standard library");
            var overloadEvidence = "maxOf(" + (expectDouble ? "Double" : "Int") + ")";
            if (!withBinding) {
                require(session.resolveCall(length) == null, "Godot call resolved without the binding KLIB");
                return overloadEvidence + ",Vector2.length:unresolved";
            }

            var godot = resolvedCall(session, length).getSignature().getSymbol();
            require(godot.getCallableId().asSingleFqName().asString().equals("godot.scripting.Vector2.length"),
                    "unexpected Godot symbol " + godot.getCallableId());
            require(session.isDoubleType(session.getExpressionType(length)), "unexpected Godot expression type");
            require(session.getContainingModule(godot) instanceof KaLibraryModule module
                    && module.getLibraryName().equals("godot-kotlin-binding"), "Godot symbol was not loaded from the binding KLIB");

            var sourceFile = session.getKlibSourceFileName(godot);
            var sourceName = sourceFile == null ? "unavailable" : Path.of(sourceFile).getFileName().toString();
            return overloadEvidence + ",Vector2.length:Double@source=" + sourceName;
        });
    }

    private static KaFunctionCall<?> resolvedCall(KaSession session, KtCallExpression expression) {
        var call = session.resolveCall(expression);
        require(call != null, "unresolved call " + expression.getText());
        return call;
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new IllegalStateException(message);
    }
}
