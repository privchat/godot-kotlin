package godot.tools;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

import org.jetbrains.kotlin.cli.FrontendConfigurationKeysKt;
import org.jetbrains.kotlin.cli.jvm.compiler.EnvironmentConfigFiles;
import org.jetbrains.kotlin.cli.jvm.compiler.KotlinCoreEnvironment;
import org.jetbrains.kotlin.com.intellij.openapi.util.Disposer;
import org.jetbrains.kotlin.compiler.plugin.CompilerPluginRegistrar;
import org.jetbrains.kotlin.config.CompilerConfiguration;
import org.jetbrains.kotlin.psi.KtLambdaExpression;
import org.jetbrains.kotlin.psi.KtPsiFactory;
import org.jetbrains.kotlin.psi.KtTreeVisitorVoid;

/** Emit only the parser's physical lambda braces and parameter arrows. */
public final class DebugLambdaHeaders {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) throw new IllegalArgumentException("Expected script directory and output directory");
        Path scripts = Path.of(args[0]);
        Path output = Path.of(args[1]);
        Files.createDirectories(output);
        if (!Files.isDirectory(scripts)) return;
        var disposable = Disposer.newDisposable("Godot debugger source headers");
        try {
            var configuration = new CompilerConfiguration();
            FrontendConfigurationKeysKt.setExtensionsStorage(configuration, new CompilerPluginRegistrar.ExtensionStorage());
            var environment = KotlinCoreEnvironment.createForProduction(disposable, configuration,
                    EnvironmentConfigFiles.NATIVE_CONFIG_FILES);
            var psi = new KtPsiFactory(environment.getProject());
            var digest = MessageDigest.getInstance("SHA-256");
            try (var files = Files.list(scripts)) {
                for (var source : files.filter(file -> file.getFileName().toString().endsWith(".kt")).sorted().toList()) {
                    var raw = Files.readAllBytes(source);
                    var text = new String(raw, java.nio.charset.StandardCharsets.UTF_8);
                    var normalized = text.replace("\r\n", "\n").replace('\r', '\n');
                    var offsets = originalOffsets(text, normalized.length());
                    var file = psi.createFile(source.getFileName().toString(), normalized);
                    if (!file.getText().equals(normalized)) throw new IOException("Unexpected Kotlin PSI text: " + source);
                    var ranges = new StringBuilder(HexFormat.of().formatHex(digest.digest(raw))).append('\n');
                    file.accept(new KtTreeVisitorVoid() {
                        @Override public void visitLambdaExpression(KtLambdaExpression expression) {
                            var literal = expression.getFunctionLiteral();
                            var open = literal.getLBrace();
                            var arrow = literal.getArrow();
                            if (open != null && arrow != null) {
                                ranges.append(offsets[open.getTextOffset()]).append('\t')
                                    .append(offsets[arrow.getTextOffset()]).append('\n');
                            }
                            super.visitLambdaExpression(expression);
                        }
                    });
                    Files.writeString(output.resolve(source.getFileName() + ".offsets"), ranges);
                }
            }
        } finally {
            Disposer.dispose(disposable);
        }
    }

    private static int[] originalOffsets(String text, int normalizedLength) {
        var offsets = new int[normalizedLength + 1];
        int position = 0;
        for (int at = 0; at < text.length(); at++) {
            offsets[position++] = at;
            if (text.charAt(at) == '\r' && at + 1 < text.length() && text.charAt(at + 1) == '\n') at++;
        }
        offsets[position] = text.length();
        return offsets;
    }
}
