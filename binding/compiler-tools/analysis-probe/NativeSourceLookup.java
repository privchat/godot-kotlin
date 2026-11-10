import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import org.jetbrains.kotlin.analysis.api.AnalyzeKt;
import org.jetbrains.kotlin.analysis.api.symbols.KaNamedFunctionSymbol;
import org.jetbrains.kotlin.com.intellij.psi.util.PsiTreeUtil;
import org.jetbrains.kotlin.psi.KtCallExpression;
import org.jetbrains.kotlin.psi.KtFile;
import org.jetbrains.kotlin.psi.KtNameReferenceExpression;
import org.jetbrains.kotlin.psi.KtNamedFunction;
import org.jetbrains.kotlin.psi.KtQualifiedExpression;

public final class NativeSourceLookup {
    public static void main(String[] args) {
        try {
            String result;
            var otherSources = Arrays.stream(args, 5, args.length).map(Path::of).toList();
            try (var project = NativeAnalysisSession.open(Path.of(args[0]), otherSources,
                    Path.of(args[1]), Path.of(args[2]), true)) {
                result = lookup(project.file(), Integer.parseInt(args[3]), Integer.parseInt(args[4]), project.files());
            }
            System.out.print(result);
        } catch (Throwable failure) {
            failure.printStackTrace();
            System.exit(1);
        }
        System.exit(0);
    }

    private static String lookup(KtFile file, int start, int end, List<KtFile> files) {
        var leaf = file.findElementAt(start);
        if (leaf == null || !(leaf.getParent() instanceof KtNameReferenceExpression reference)
                || reference.getReferencedNameElement() != leaf
                || leaf.getTextRange().getEndOffset() != end
                || !(reference.getParent() instanceof KtCallExpression call)
                || call.getCalleeExpression() != reference
                || call.getValueArgumentList() == null || !call.getValueArguments().isEmpty()
                || !call.getLambdaArguments().isEmpty() || !call.getTypeArguments().isEmpty()
                || call.getParent() instanceof KtQualifiedExpression qualified && qualified.getSelectorExpression() == call
                || PsiTreeUtil.hasErrorElements(file)) return "";
        return AnalyzeKt.analyze(file, session -> {
            var resolved = session.resolveCall(call);
            if (resolved == null || !(resolved.getSignature().getSymbol() instanceof KaNamedFunctionSymbol symbol)
                    || symbol.isSuspend() || symbol.getReceiverParameter() != null
                    || !symbol.getTypeParameters().isEmpty() || !symbol.getValueParameters().isEmpty()
                    || !symbol.getContextParameters().isEmpty()
                    || !(symbol.getPsi() instanceof KtNamedFunction declaration)
                    || !(declaration.getContainingFile() instanceof KtFile target)
                    || declaration.getNameIdentifier() == null) return "";
            String fileName;
            if (target == file) {
                if (!declaration.isLocal()) return "";
                fileName = "buffer.kt";
            } else {
                if (declaration.getParent() != target || target.getVirtualFile() == null || !files.contains(target)
                        || files.stream().anyMatch(PsiTreeUtil::hasErrorElements) || symbol.getCallableId() == null) return "";
                var path = Path.of(target.getVirtualFile().getPath());
                var callable = symbol.getCallableId().asSingleFqName();
                if (file.getImportDirectives().stream().filter(directive -> !directive.isAllUnder()
                        && directive.getAliasName() == null && callable.equals(directive.getImportedFqName())).count() != 1) {
                    return "";
                }
                fileName = path.getFileName().toString();
            }
            var name = declaration.getNameIdentifier();
            if (!name.getText().equals(leaf.getText())) return "";
            long line = 1 + target.getText().substring(0, name.getTextOffset()).chars().filter(c -> c == '\n').count();
            return "LOOKUP false false\n1 " + name.getText() + " " + fileName + " " + line;
        });
    }
}
