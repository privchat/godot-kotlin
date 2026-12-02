package godot.completion;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.TreeSet;
import java.util.regex.Pattern;

import org.jetbrains.kotlin.cli.FrontendConfigurationKeysKt;
import org.jetbrains.kotlin.cli.jvm.compiler.EnvironmentConfigFiles;
import org.jetbrains.kotlin.cli.jvm.compiler.KotlinCoreEnvironment;
import org.jetbrains.kotlin.com.intellij.openapi.util.Disposer;
import org.jetbrains.kotlin.com.intellij.psi.util.PsiTreeUtil;
import org.jetbrains.kotlin.compiler.plugin.CompilerPluginRegistrar;
import org.jetbrains.kotlin.config.CompilerConfiguration;
import org.jetbrains.kotlin.psi.KtBlockStringTemplateEntry;
import org.jetbrains.kotlin.psi.KtCallExpression;
import org.jetbrains.kotlin.psi.KtExpression;
import org.jetbrains.kotlin.psi.KtFile;
import org.jetbrains.kotlin.psi.KtLambdaExpression;
import org.jetbrains.kotlin.psi.KtNameReferenceExpression;
import org.jetbrains.kotlin.psi.KtNamedFunction;
import org.jetbrains.kotlin.psi.KtProperty;
import org.jetbrains.kotlin.psi.KtPsiFactory;
import org.jetbrains.kotlin.psi.KtQualifiedExpression;
import org.jetbrains.kotlin.psi.KtSimpleNameStringTemplateEntry;

/** Extracts a bounded authored use shape. Only the subsequent compiler run can resolve it. */
public final class SourceLookupShape {
    private static final int MAX_ENVELOPE = 16_384;
    private static final int MAX_REFERENCES = 256;
    private static final Pattern SIMPLE_NAME = Pattern.compile("[A-Za-z_][A-Za-z_0-9]*");
    private static final Pattern IMPORT_PATH = Pattern.compile("[A-Za-z_][A-Za-z_0-9]*(?:\\.[A-Za-z_][A-Za-z_0-9]*)+");

    private SourceLookupShape() {}

    public static void main(String[] args) throws Exception {
        if (args.length != 3) return;
        Path input = Path.of(args[0]);
        if (Files.size(input) > 256_000) return;
        String text = Files.readString(input);
        int start = Integer.parseInt(args[1]);
        int end = Integer.parseInt(args[2]);
        if (start < 0 || end <= start || end > text.length()) return;
        var disposable = Disposer.newDisposable("Godot Kotlin lookup shape");
        try {
            var configuration = new CompilerConfiguration();
            FrontendConfigurationKeysKt.setExtensionsStorage(configuration, new CompilerPluginRegistrar.ExtensionStorage());
            var env = KotlinCoreEnvironment.createForProduction(disposable, configuration,
                    EnvironmentConfigFiles.NATIVE_CONFIG_FILES);
            var file = new KtPsiFactory(env.getProject()).createFile("buffer.kt", text);
            if (file.getText().equals(text)) System.out.print(shape(file, start, end));
        } finally {
            Disposer.dispose(disposable);
        }
    }

    private static String shape(KtFile file, int start, int end) {
        var leaf = file.findElementAt(start);
        if (leaf == null || !(leaf.getParent() instanceof KtNameReferenceExpression reference)
                || reference.getReferencedNameElement() != leaf || leaf.getTextOffset() != start
                || leaf.getTextRange().getEndOffset() != end || PsiTreeUtil.hasErrorElements(file)) return "";
        String visibleName = leaf.getText();
        if (!SIMPLE_NAME.matcher(visibleName).matches()) return "";

        boolean insideTemplate = PsiTreeUtil.getParentOfType(reference, KtSimpleNameStringTemplateEntry.class,
                KtBlockStringTemplateEntry.class) != null;
        boolean isCall = reference.getParent() instanceof KtCallExpression call && call.getCalleeExpression() == reference;
        boolean isSelector = reference.getParent() instanceof KtQualifiedExpression scope
                && scope.getSelectorExpression() == reference;
        if (!isCall && (!insideTemplate || isSelector)) return "";
        var top = PsiTreeUtil.findFirstParent(reference, node -> node.getParent() == file);
        KtExpression envelope;
        if (top instanceof KtProperty property && property.getDelegateExpression() == null
                && property.getReceiverTypeReference() == null && property.getContextParameters().isEmpty()) {
            envelope = property.getInitializer();
        } else if (top instanceof KtNamedFunction function && !function.hasBlockBody()
                && function.getReceiverTypeReference() == null && function.getValueParameters().isEmpty()
                && function.getTypeParameters().isEmpty() && function.getContextParameters().isEmpty()) {
            envelope = function.getBodyExpression();
        } else {
            return "";
        }
        if (envelope == null || envelope.getTextLength() > MAX_ENVELOPE
                || !PsiTreeUtil.isAncestor(envelope, reference, false)
                || PsiTreeUtil.getParentOfType(reference, KtLambdaExpression.class, true, KtFile.class) != null) return "";

        var references = PsiTreeUtil.findChildrenOfType(envelope, KtNameReferenceExpression.class);
        if (references.size() > MAX_REFERENCES) return "";
        for (var candidate : references) {
            String name = candidate.getReferencedNameElement().getText();
            if (!SIMPLE_NAME.matcher(name).matches()) return "";
        }
        String target = "";
        var aliases = new ArrayList<String>();
        var aliasNames = new TreeSet<String>();
        for (var directive : file.getImportDirectives()) {
            String alias = directive.getAliasName();
            // An operator alias can participate even when the authored expression never spells it.
            // Keep every explicit alias so the host proves both ordinary and implicit candidates.
            if (alias == null) continue;
            var path = directive.getImportedFqName();
            if (!SIMPLE_NAME.matcher(alias).matches() || path == null
                    || !IMPORT_PATH.matcher(path.asString()).matches() || directive.isAllUnder()
                    || !aliasNames.add(alias) || aliases.size() >= 4) return "";
            long visibleImports = file.getImportDirectives().stream().filter(item -> {
                var imported = item.getImportedFqName();
                if (imported == null || item.isAllUnder()) return false;
                return alias.equals(item.getAliasName() == null ? imported.shortName().asString() : item.getAliasName());
            }).count();
            if (visibleImports != 1) return "";
            aliases.add(alias + "\t" + path.asString());
            if (alias.equals(visibleName)) target = path.asString();
        }
        if (!insideTemplate && target.isEmpty()) return "";
        var range = envelope.getTextRange();
        StringBuilder out = new StringBuilder("PSI1\t").append(start).append('\t').append(end).append('\t')
                .append(range.getStartOffset()).append('\t').append(range.getEndOffset()).append('\t')
                .append(isCall ? "call" : "read").append('\t').append(visibleName).append('\t')
                .append(insideTemplate ? "template" : "alias").append('\t').append(target).append('\n');
        for (String alias : aliases) out.append("ALIAS\t").append(alias).append('\n');
        return out.toString();
    }
}
