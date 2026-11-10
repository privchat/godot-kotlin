import java.nio.file.Path;
import org.jetbrains.kotlin.analysis.api.AnalyzeKt;
import org.jetbrains.kotlin.analysis.api.symbols.KaNamedFunctionSymbol;
import org.jetbrains.kotlin.com.intellij.psi.PsiErrorElement;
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
            try (var project = NativeAnalysisSession.open(Path.of(args[0]), Path.of(args[1]), Path.of(args[2]), true)) {
                result = lookup(project.file(), Integer.parseInt(args[3]), Integer.parseInt(args[4]));
            }
            System.out.print(result);
        } catch (Throwable failure) {
            failure.printStackTrace();
            System.exit(1);
        }
        System.exit(0);
    }

    private static String lookup(KtFile file, int start, int end) {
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
                    || !declaration.isLocal() || declaration.getContainingFile() != file
                    || declaration.getNameIdentifier() == null) return "";
            var name = declaration.getNameIdentifier();
            if (!name.getText().equals(leaf.getText())) return "";
            long line = 1 + file.getText().substring(0, name.getTextOffset()).chars().filter(c -> c == '\n').count();
            return "LOOKUP false false\n1 " + name.getText() + " buffer.kt " + line;
        });
    }
}
