import java.nio.file.Path;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import org.jetbrains.kotlin.KtNodeTypes;
import org.jetbrains.kotlin.analysis.api.AnalyzeKt;
import org.jetbrains.kotlin.analysis.api.KaSession;
import org.jetbrains.kotlin.analysis.api.resolution.KaFunctionCall;
import org.jetbrains.kotlin.analysis.api.signatures.KaVariableSignature;
import org.jetbrains.kotlin.analysis.api.symbols.KaNamedFunctionSymbol;
import org.jetbrains.kotlin.analysis.api.symbols.KaValueParameterSymbol;
import org.jetbrains.kotlin.com.intellij.psi.util.PsiTreeUtil;
import org.jetbrains.kotlin.psi.KtCallExpression;
import org.jetbrains.kotlin.psi.KtConstantExpression;
import org.jetbrains.kotlin.psi.KtExpression;
import org.jetbrains.kotlin.psi.KtFile;
import org.jetbrains.kotlin.psi.KtNameReferenceExpression;
import org.jetbrains.kotlin.psi.KtNamedFunction;
import org.jetbrains.kotlin.psi.KtQualifiedExpression;
import org.jetbrains.kotlin.psi.KtStringTemplateExpression;
import org.jetbrains.kotlin.psi.KtValueArgument;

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
                || call.getValueArgumentList() == null || call.getValueArguments().size() > 2
                || !call.getLambdaArguments().isEmpty() || !call.getTypeArguments().isEmpty()
                || call.getParent() instanceof KtQualifiedExpression qualified && qualified.getSelectorExpression() == call
                || PsiTreeUtil.hasErrorElements(file)) return "";
        var arguments = call.getValueArguments();
        if (arguments.stream().anyMatch(argument -> argument.getSpreadElement() != null
                || !isLiteral(argument.getArgumentExpression()))) return "";
        return AnalyzeKt.analyze(file, session -> {
            var resolved = session.resolveCall(call);
            if (resolved == null || !(resolved.getSignature().getSymbol() instanceof KaNamedFunctionSymbol symbol)
                    || symbol.isSuspend() || symbol.getReceiverParameter() != null
                    || !symbol.getTypeParameters().isEmpty() || symbol.getValueParameters().size() != arguments.size()
                    || !matchesArguments(session, resolved, arguments)
                    || !symbol.getContextParameters().isEmpty()
                    || !(symbol.getPsi() instanceof KtNamedFunction declaration)
                    || !(declaration.getContainingFile() instanceof KtFile target)
                    || declaration.getNameIdentifier() == null) return "";
            String fileName;
            if (target == file) {
                if (!arguments.isEmpty() || !declaration.isLocal()) return "";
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

    private static boolean isLiteral(KtExpression expression) {
        return expression instanceof KtConstantExpression constant
                && constant.getNode().getElementType() == KtNodeTypes.INTEGER_CONSTANT
                || expression instanceof KtStringTemplateExpression string && !string.hasInterpolation();
    }

    private static boolean matchesArguments(KaSession session, KaFunctionCall<?> call, List<KtValueArgument> arguments) {
        var mapping = call.getValueArgumentMapping();
        if (mapping.size() != arguments.size()) return false;
        var seen = new HashSet<KaValueParameterSymbol>();
        for (var argument : arguments) {
            var literal = argument.getArgumentExpression();
            var parameter = mapping.get(literal);
            var label = argument.getArgumentName();
            if (parameter == null || parameter.getSymbol().isVararg() || !seen.add(parameter.getSymbol())
                    || label != null && !label.getAsName().equals(parameter.getSymbol().getName())
                    || !matchesLiteral(session, parameter, literal)) return false;
        }
        return true;
    }

    private static boolean matchesLiteral(KaSession session, KaVariableSignature<KaValueParameterSymbol> parameter,
                                          KtExpression literal) {
        var actual = session.getExpressionType(literal);
        if (actual == null) return false;
        var expected = parameter.getReturnType();
        if (session.isNullable(actual) || session.isNullable(expected)) return false;
        return literal instanceof KtStringTemplateExpression
                ? session.isStringType(actual) && session.isStringType(expected)
                : session.isIntType(actual) && session.isIntType(expected);
    }
}
