import java.nio.file.Path;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import org.jetbrains.kotlin.KtNodeTypes;
import org.jetbrains.kotlin.analysis.api.AnalyzeKt;
import org.jetbrains.kotlin.analysis.api.KaSession;
import org.jetbrains.kotlin.analysis.api.base.KaConstantValue;
import org.jetbrains.kotlin.analysis.api.components.KaSubtypingErrorTypePolicy;
import org.jetbrains.kotlin.analysis.api.resolution.KaFunctionCall;
import org.jetbrains.kotlin.analysis.api.signatures.KaVariableSignature;
import org.jetbrains.kotlin.analysis.api.symbols.KaLocalVariableSymbol;
import org.jetbrains.kotlin.analysis.api.symbols.KaNamedFunctionSymbol;
import org.jetbrains.kotlin.analysis.api.symbols.KaValueParameterSymbol;
import org.jetbrains.kotlin.analysis.api.types.KaType;
import org.jetbrains.kotlin.com.intellij.psi.util.PsiTreeUtil;
import org.jetbrains.kotlin.lexer.KtTokens;
import org.jetbrains.kotlin.psi.KtCallExpression;
import org.jetbrains.kotlin.psi.KtConstantExpression;
import org.jetbrains.kotlin.psi.KtDotQualifiedExpression;
import org.jetbrains.kotlin.psi.KtExpression;
import org.jetbrains.kotlin.psi.KtFile;
import org.jetbrains.kotlin.psi.KtImportDirective;
import org.jetbrains.kotlin.psi.KtNameReferenceExpression;
import org.jetbrains.kotlin.psi.KtNamedFunction;
import org.jetbrains.kotlin.psi.KtPrefixExpression;
import org.jetbrains.kotlin.psi.KtProperty;
import org.jetbrains.kotlin.psi.KtQualifiedExpression;
import org.jetbrains.kotlin.psi.KtStringTemplateExpression;
import org.jetbrains.kotlin.psi.KtValueArgument;

public final class NativeSourceLookup {
    // Surplus arguments exist only to fill one vararg slot, so the shape stays bounded even though the
    // accepted arity no longer stops at two.
    private static final int ARGUMENT_CEILING = 16;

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
                || call.getValueArgumentList() == null || call.getValueArguments().size() > ARGUMENT_CEILING
                || !call.getLambdaArguments().isEmpty() || !call.getTypeArguments().isEmpty()
                || PsiTreeUtil.hasErrorElements(file)) return "";
        var qualified = call.getParent() instanceof KtQualifiedExpression parent && parent.getSelectorExpression() == call
                ? parent : null;
        if (qualified != null && !(qualified instanceof KtDotQualifiedExpression)) return "";
        var arguments = call.getValueArguments();
        if (arguments.stream().anyMatch(argument -> !isLiteral(argument.getArgumentExpression())
                && !(argument.getArgumentExpression() instanceof KtNameReferenceExpression)
                && !(argument.getArgumentExpression() instanceof KtCallExpression))) return "";
        return AnalyzeKt.analyze(file, session -> {
            var resolved = session.resolveCall(call);
            if (resolved == null || !(resolved.getSignature().getSymbol() instanceof KaNamedFunctionSymbol symbol)
                    || symbol.isSuspend() || symbol.getReceiverParameter() != null
                    || !symbol.getTypeParameters().isEmpty() || !withinSignature(symbol, arguments.size())
                    || !matchesArguments(session, resolved, arguments)
                    || !symbol.getContextParameters().isEmpty()
                    || !(symbol.getPsi() instanceof KtNamedFunction declaration)
                    || !(declaration.getContainingFile() instanceof KtFile target)
                    || declaration.getNameIdentifier() == null) return "";
            var name = declaration.getNameIdentifier();
            var requestedName = leaf.getText();
            String fileName;
            if (target == file) {
                if (qualified != null || !arguments.isEmpty() || !declaration.isLocal() || !name.getText().equals(requestedName)) return "";
                fileName = "buffer.kt";
            } else {
                if (declaration.getParent() != target || target.getVirtualFile() == null || !files.contains(target)
                        || files.stream().anyMatch(PsiTreeUtil::hasErrorElements) || symbol.getCallableId() == null) return "";
                var path = Path.of(target.getVirtualFile().getPath());
                var callable = symbol.getCallableId();
                var canonicalName = callable.getCallableName().asString();
                if (!name.getText().equals(canonicalName) && !name.getText().equals("`" + canonicalName + "`")) return "";
                if (qualified != null) {
                    if (!requestedName.equals(canonicalName)
                            || !qualified.getReceiverExpression().getText().equals(callable.getPackageName().asString())) return "";
                } else {
                    var visibleImports = file.getImportDirectives().stream()
                            .filter(directive -> requestedName.equals(visibleImportName(directive))).toList();
                    var exactImports = visibleImports.stream()
                            .filter(directive -> callable.asSingleFqName().equals(directive.getImportedFqName())).toList();
                    if (exactImports.size() != 1 || visibleImports.size() > 1
                            && visibleImports.stream().anyMatch(directive -> directive.getAliasName() != null)) return "";
                }
                fileName = path.getFileName().toString();
            }
            long line = 1 + target.getText().substring(0, name.getTextOffset()).chars().filter(c -> c == '\n').count();
            return "LOOKUP false false\n1 " + requestedName + " " + fileName + " " + line;
        });
    }

    /** Two ordinary parameters plus at most one vararg slot; arguments beyond the accepted pair land in that vararg. */
    private static boolean withinSignature(KaNamedFunctionSymbol symbol, int arguments) {
        var parameters = symbol.getValueParameters();
        var varargs = parameters.stream().filter(KaValueParameterSymbol::isVararg).count();
        return varargs <= 1 && parameters.size() - varargs <= 2 && (arguments <= 2 || varargs == 1);
    }

    private static String visibleImportName(KtImportDirective directive) {
        var imported = directive.getImportedFqName();
        if (imported == null || directive.isAllUnder()) return null;
        var alias = directive.getAliasName();
        return alias == null ? imported.shortName().asString() : alias;
    }

    private static boolean isLiteral(KtExpression expression) {
        if (expression instanceof KtPrefixExpression prefix) {
            var operator = prefix.getOperationToken();
            if (operator != KtTokens.PLUS && operator != KtTokens.MINUS
                    || !(prefix.getBaseExpression() instanceof KtConstantExpression constant)) return false;
            var token = constant.getNode().getElementType();
            return token == KtNodeTypes.INTEGER_CONSTANT || token == KtNodeTypes.FLOAT_CONSTANT;
        }
        if (expression instanceof KtConstantExpression constant) {
            var token = constant.getNode().getElementType();
            return token == KtNodeTypes.INTEGER_CONSTANT || token == KtNodeTypes.BOOLEAN_CONSTANT
                    || token == KtNodeTypes.FLOAT_CONSTANT || token == KtNodeTypes.CHARACTER_CONSTANT;
        }
        return expression instanceof KtStringTemplateExpression string && !string.hasInterpolation();
    }

    private static boolean matchesArguments(KaSession session, KaFunctionCall<?> call, List<KtValueArgument> arguments) {
        var mapping = call.getValueArgumentMapping();
        if (mapping.size() != arguments.size()) return false;
        var seen = new HashSet<KaValueParameterSymbol>();
        for (var argument : arguments) {
            var expression = argument.getArgumentExpression();
            var parameter = mapping.get(expression);
            var label = argument.getArgumentName();
            if (parameter == null) return false;
            var symbol = parameter.getSymbol();
            boolean spread = argument.getSpreadElement() != null;
            if (label != null && !label.getAsName().equals(symbol.getName())) return false;
            boolean arrayArgument = symbol.isVararg() && (spread || label != null);
            if (spread && !arrayArgument) return false;
            if (arrayArgument && mapping.values().stream().filter(mapped -> mapped.getSymbol().equals(symbol)).count() != 1) {
                return false;
            }
            if ((!seen.add(symbol) && !symbol.isVararg())
                    || !matchesArgumentType(session, parameter, expression, arrayArgument)) return false;
        }
        return call.getSignature().getValueParameters().stream().allMatch(parameter ->
                seen.contains(parameter.getSymbol())
                        // K2 fills an omitted vararg with an empty array, so no element mapping is left to prove.
                        || parameter.getSymbol().isVararg()
                        || parameter.getSymbol().getHasDefaultValue());
    }

    private static boolean matchesArgumentType(KaSession session, KaVariableSignature<KaValueParameterSymbol> parameter,
                                               KtExpression expression, boolean arrayArgument) {
        var literal = expression;
        if (expression instanceof KtNameReferenceExpression reference) {
            if (!(session.resolveSymbol(reference) instanceof KaLocalVariableSymbol variable)
                    || !(variable.getPsi() instanceof KtProperty property) || !property.isLocal() || property.isVar()
                    || property.getContainingFile() != expression.getContainingFile()) return false;
            literal = property.getInitializer();
            if (arrayArgument) {
                var elementType = parameter.getReturnType();
                if (literal == null || session.isNullable(elementType)
                        || !isPrimitiveArrayElementType(session, elementType)) return false;
                var expressionType = session.getExpressionType(expression);
                // K2 can retain the declared type when the initializer is invalid.
                var initializerType = session.getExpressionType(literal);
                var arrayType = session.getVarargArrayType(parameter.getSymbol());
                var strict = KaSubtypingErrorTypePolicy.STRICT;
                return expressionType != null && initializerType != null && arrayType != null
                        && !session.isNullable(arrayType)
                        && session.semanticallyEquals(arrayType, expressionType, strict)
                        && session.semanticallyEquals(arrayType, variable.getReturnType(), strict)
                        && session.semanticallyEquals(arrayType, initializerType, strict);
            }
            if (!isLiteral(literal) || !matchesLiteralType(session, variable.getReturnType(), literal)) return false;
        } else if (arrayArgument) {
            return expression instanceof KtCallExpression factory && matchesArrayFactory(session, parameter, factory);
        }
        var expressionType = session.getExpressionType(expression);
        // A positional vararg signature exposes the element type.
        var parameterType = parameter.getReturnType();
        return matchesLiteralType(session, expressionType, literal)
                && session.semanticallyEquals(expressionType, parameterType, KaSubtypingErrorTypePolicy.STRICT);
    }

    /** Prove direct stdlib factories without allowing arbitrary computed arguments into the standalone resolver. */
    private static boolean matchesArrayFactory(KaSession session, KaVariableSignature<KaValueParameterSymbol> parameter,
                                               KtCallExpression factory) {
        var arguments = factory.getValueArguments();
        if (arguments.isEmpty() || arguments.size() > ARGUMENT_CEILING || !factory.getLambdaArguments().isEmpty()
                || !factory.getTypeArguments().isEmpty()) return false;

        var elementType = parameter.getReturnType();
        if (session.isNullable(elementType)) return false;
        var expectedName = arrayFactoryName(session, elementType);
        if (expectedName == null) return false;
        var call = session.resolveCall(factory);
        if (call == null || !(call.getSignature().getSymbol() instanceof KaNamedFunctionSymbol symbol)
                || symbol.getCallableId() == null || symbol.getPsi() != null
                || !symbol.getCallableId().asSingleFqName().asString().equals(expectedName)) return false;

        var expectedArray = session.getVarargArrayType(parameter.getSymbol());
        var actualArray = session.getExpressionType(factory);
        var strict = KaSubtypingErrorTypePolicy.STRICT;
        if (expectedArray == null || actualArray == null || session.isNullable(expectedArray)
                || !session.semanticallyEquals(expectedArray, actualArray, strict)) return false;
        var mapping = call.getValueArgumentMapping();
        if (mapping.size() != arguments.size()) return false;
        for (var argument : arguments) {
            var expression = argument.getArgumentExpression();
            if (argument.getArgumentName() != null || argument.getSpreadElement() != null || !isLiteral(expression)
                    || !mapping.containsKey(expression)) return false;
            var type = session.getExpressionType(expression);
            if (!matchesLiteralType(session, type, expression) || !session.semanticallyEquals(type, elementType, strict)) {
                return false;
            }
        }
        return true;
    }

    private static String arrayFactoryName(KaSession session, KaType type) {
        if (session.isStringType(type)) return "kotlin.arrayOf";
        if (session.isBooleanType(type)) return "kotlin.booleanArrayOf";
        if (session.isCharType(type)) return "kotlin.charArrayOf";
        if (session.isByteType(type)) return "kotlin.byteArrayOf";
        if (session.isShortType(type)) return "kotlin.shortArrayOf";
        if (session.isIntType(type)) return "kotlin.intArrayOf";
        if (session.isLongType(type)) return "kotlin.longArrayOf";
        if (session.isFloatType(type)) return "kotlin.floatArrayOf";
        if (session.isDoubleType(type)) return "kotlin.doubleArrayOf";
        return null;
    }

    /** Element types whose array the worker names exactly: the primitive arrays and a non-null `String`. */
    private static boolean isPrimitiveArrayElementType(KaSession session, KaType type) {
        return arrayFactoryName(session, type) != null;
    }

    private static boolean matchesLiteralType(KaSession session, KaType type, KtExpression literal) {
        if (type == null || session.isNullable(type)) return false;
        var base = literal instanceof KtPrefixExpression prefix ? prefix.getBaseExpression() : literal;
        if (base instanceof KtStringTemplateExpression) return session.isStringType(type);
        if (!(base instanceof KtConstantExpression constant)) return false;
        if (constant.getNode().getElementType() == KtNodeTypes.BOOLEAN_CONSTANT) return session.isBooleanType(type);
        if (constant.getNode().getElementType() == KtNodeTypes.CHARACTER_CONSTANT) {
            return session.isCharType(type) && validCharacterLiteral(constant.getText());
        }
        var text = constant.getText();
        if (constant.getNode().getElementType() == KtNodeTypes.FLOAT_CONSTANT) {
            var number = text.replace("_", "");
            boolean single = number.endsWith("f") || number.endsWith("F");
            return single ? session.isFloatType(type) && Float.isFinite(Float.parseFloat(number))
                    : session.isDoubleType(type) && Double.isFinite(Double.parseDouble(number));
        }
        if (text.endsWith("L")) return session.isLongType(type);
        if (session.isIntType(type)) return true;
        if (!session.isLongType(type) && !session.isByteType(type) && !session.isShortType(type)) return false;
        var value = session.evaluate(literal);
        return session.isLongType(type) && value instanceof KaConstantValue.LongValue
                || session.isByteType(type) && value instanceof KaConstantValue.ByteValue
                || session.isShortType(type) && value instanceof KaConstantValue.ShortValue;
    }

    private static boolean validCharacterLiteral(String text) {
        if (text.length() < 3 || text.charAt(0) != '\'' || text.charAt(text.length() - 1) != '\'') return false;
        var body = text.substring(1, text.length() - 1);
        if (body.length() == 1) return "'\\\r\n".indexOf(body.charAt(0)) < 0;
        return body.length() == 2 && body.charAt(0) == '\\' && "tbnr'\"\\$".indexOf(body.charAt(1)) >= 0
                || body.length() == 6 && body.startsWith("\\u") && body.substring(2).matches("[0-9a-fA-F]{4}");
    }
}
