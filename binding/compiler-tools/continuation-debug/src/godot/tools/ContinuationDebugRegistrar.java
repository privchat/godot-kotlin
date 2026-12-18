package godot.tools;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Base64;
import java.util.BitSet;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Predicate;
import java.util.regex.Pattern;
import kotlin.Unit;
import org.jetbrains.kotlin.backend.common.extensions.IrGenerationExtension;
import org.jetbrains.kotlin.backend.common.extensions.IrPluginContext;
import org.jetbrains.kotlin.compiler.plugin.CompilerPluginRegistrar;
import org.jetbrains.kotlin.config.CompilerConfiguration;
import org.jetbrains.kotlin.descriptors.ClassKind;
import org.jetbrains.kotlin.descriptors.DescriptorVisibilities;
import org.jetbrains.kotlin.descriptors.Modality;
import org.jetbrains.kotlin.ir.IrElement;
import org.jetbrains.kotlin.ir.IrFileEntry;
import org.jetbrains.kotlin.ir.IrStatement;
import org.jetbrains.kotlin.ir.builders.Scope;
import org.jetbrains.kotlin.ir.declarations.IrDeclaration;
import org.jetbrains.kotlin.ir.declarations.IrClass;
import org.jetbrains.kotlin.ir.declarations.IrDeclarationOrigin;
import org.jetbrains.kotlin.ir.declarations.IrFile;
import org.jetbrains.kotlin.ir.declarations.IrFunction;
import org.jetbrains.kotlin.ir.declarations.IrLocalDelegatedProperty;
import org.jetbrains.kotlin.ir.declarations.IrModuleFragment;
import org.jetbrains.kotlin.ir.declarations.IrParameterKind;
import org.jetbrains.kotlin.ir.declarations.IrSimpleFunction;
import org.jetbrains.kotlin.ir.declarations.IrTypeParameter;
import org.jetbrains.kotlin.ir.declarations.IrValueDeclaration;
import org.jetbrains.kotlin.ir.declarations.IrValueParameter;
import org.jetbrains.kotlin.ir.declarations.IrVariable;
import org.jetbrains.kotlin.ir.expressions.IrBlock;
import org.jetbrains.kotlin.ir.expressions.IrBlockBody;
import org.jetbrains.kotlin.ir.expressions.IrBody;
import org.jetbrains.kotlin.ir.expressions.IrBranch;
import org.jetbrains.kotlin.ir.expressions.IrBreakContinue;
import org.jetbrains.kotlin.ir.expressions.IrCall;
import org.jetbrains.kotlin.ir.expressions.IrClassReference;
import org.jetbrains.kotlin.ir.expressions.IrCallableReference;
import org.jetbrains.kotlin.ir.expressions.IrCatch;
import org.jetbrains.kotlin.ir.expressions.IrConst;
import org.jetbrains.kotlin.ir.expressions.IrConstKind;
import org.jetbrains.kotlin.ir.expressions.IrComposite;
import org.jetbrains.kotlin.ir.expressions.IrContinue;
import org.jetbrains.kotlin.ir.expressions.IrDoWhileLoop;
import org.jetbrains.kotlin.ir.expressions.IrConstructorCall;
import org.jetbrains.kotlin.ir.expressions.IrElseBranch;
import org.jetbrains.kotlin.ir.expressions.IrExpression;
import org.jetbrains.kotlin.ir.expressions.IrExpressionBody;
import org.jetbrains.kotlin.ir.expressions.IrFunctionAccessExpression;
import org.jetbrains.kotlin.ir.expressions.IrFunctionExpression;
import org.jetbrains.kotlin.ir.expressions.IrFunctionReference;
import org.jetbrains.kotlin.ir.expressions.IrGetClass;
import org.jetbrains.kotlin.ir.expressions.IrGetEnumValue;
import org.jetbrains.kotlin.ir.expressions.IrFieldAccessExpression;
import org.jetbrains.kotlin.ir.expressions.IrGetField;
import org.jetbrains.kotlin.ir.expressions.IrGetObjectValue;
import org.jetbrains.kotlin.ir.expressions.IrGetValue;
import org.jetbrains.kotlin.ir.expressions.IrLoop;
import org.jetbrains.kotlin.ir.expressions.IrPropertyReference;
import org.jetbrains.kotlin.ir.expressions.IrReturn;
import org.jetbrains.kotlin.ir.expressions.IrReturnableBlock;
import org.jetbrains.kotlin.ir.expressions.IrRichCallableReference;
import org.jetbrains.kotlin.ir.expressions.IrSetField;
import org.jetbrains.kotlin.ir.expressions.IrSetValue;
import org.jetbrains.kotlin.ir.expressions.IrSpreadElement;
import org.jetbrains.kotlin.ir.expressions.IrStatementOrigin;
import org.jetbrains.kotlin.ir.expressions.IrStringConcatenation;
import org.jetbrains.kotlin.ir.expressions.IrThrow;
import org.jetbrains.kotlin.ir.expressions.IrTry;
import org.jetbrains.kotlin.ir.expressions.IrTypeOperator;
import org.jetbrains.kotlin.ir.expressions.IrTypeOperatorCall;
import org.jetbrains.kotlin.ir.expressions.IrVararg;
import org.jetbrains.kotlin.ir.expressions.IrVarargElement;
import org.jetbrains.kotlin.ir.expressions.IrWhen;
import org.jetbrains.kotlin.ir.expressions.IrWhileLoop;
import org.jetbrains.kotlin.ir.expressions.impl.BuildersKt;
import org.jetbrains.kotlin.ir.expressions.impl.IrConstImpl;
import org.jetbrains.kotlin.ir.symbols.IrClassSymbol;
import org.jetbrains.kotlin.ir.symbols.IrSimpleFunctionSymbol;
import org.jetbrains.kotlin.ir.symbols.IrTypeParameterSymbol;
import org.jetbrains.kotlin.ir.symbols.IrValueSymbol;
import org.jetbrains.kotlin.ir.types.IrSimpleType;
import org.jetbrains.kotlin.ir.types.IrStarProjection;
import org.jetbrains.kotlin.ir.types.IrType;
import org.jetbrains.kotlin.ir.types.IrTypeProjection;
import org.jetbrains.kotlin.ir.types.IrTypesKt;
import org.jetbrains.kotlin.ir.types.SimpleTypeNullability;
import org.jetbrains.kotlin.ir.util.IrUtilsKt;
import org.jetbrains.kotlin.ir.visitors.IrElementTransformerVoid;
import org.jetbrains.kotlin.ir.visitors.IrVisitor;
import org.jetbrains.kotlin.com.intellij.psi.tree.IElementType;
import org.jetbrains.kotlin.lexer.KotlinLexer;
import org.jetbrains.kotlin.lexer.KtTokens;
import org.jetbrains.kotlin.name.CallableId;
import org.jetbrains.kotlin.name.FqName;
import org.jetbrains.kotlin.name.Name;

/** Host-only pass. Resolved expressions keep their type, symbol, enclosing scope and evaluation position. */
public final class ContinuationDebugRegistrar extends CompilerPluginRegistrar {
    @Override public String getPluginId() { return "godot.kotlin.continuation-debug"; }

    @Override public boolean getSupportsK2() { return true; }

    @Override public void registerExtensions(ExtensionStorage extensions, CompilerConfiguration configuration) {
        extensions.registerExtension(IrGenerationExtension.Companion, new ContinuationLines());
    }

    private static final class ContinuationLines implements IrGenerationExtension {
        @Override public void generate(IrModuleFragment module, IrPluginContext context) {
            var files = module.getFiles().stream().filter(file -> {
                var path = Path.of(file.getFileEntry().getName());
                return path.getParent() != null && path.getParent().getFileName().toString().equals("godotScriptSources");
            }).toList();
            if (files.isEmpty()) return;
            var scriptFiles = Set.copyOf(files);

            var hook = debugHook(context, "debugContinuationLine");
            var localsHook = debugHook(context, "debugContinuationWithLocals");
            var activeHook = debugHook(context, "debugContinuationActive");
            var saveScope = debugHook(context, "saveDebugContinuationScope");
            var captureFrame = debugHook(context, "captureDebugContinuationFrame");
            var saveStoredScope = debugHook(context, "saveStoredDebugContinuationScope");
            var beginStoredCallback = debugHook(context, "beginStoredDebugCallback");
            var restoreScope = debugHook(context, "restoreDebugContinuationScope");
            var positionScope = debugHook(context, "setDebugContinuationPosition");
            var refreshWriteback = debugHook(context, "refreshDebugIndexedWritebackLocals");
            var bindEngineRest = debugHook(context, "bindDebugEngineRest");
            var beginAccessor = debugHook(context, "beginDebugAccessor");
            var endAuthoredFrame = debugHook(context, "endDebugAuthoredFrame");
            var beginDirectMethod = debugHook(context, "beginDebugDirectMethod");
            var inAccessor = debugHook(context, "inDebugAccessor");
            var beginMemberOperator = debugHook(context, "beginDebugMemberOperator");
            var inMemberOperator = debugHook(context, "inDebugMemberOperator");
            for (IrFile file : files) {
                var path = Path.of(file.getFileEntry().getName());
                try {
                    file.transform(new Continuations(context, hook, localsHook, activeHook, saveScope,
                        captureFrame, saveStoredScope, beginStoredCallback, restoreScope, beginAccessor, endAuthoredFrame, inAccessor, beginDirectMethod,
                        beginMemberOperator, inMemberOperator, positionScope, refreshWriteback, bindEngineRest,
                        scriptFiles, file.getFileEntry(), Files.readAllLines(path),
                        SourceLambdaSignature.read(path),
                        "res://scripts/" + path.getFileName()), null);
                } catch (IOException e) {
                    throw new IllegalStateException("Cannot map debugger lines in " + path, e);
                }
            }
        }
    }

    private static IrSimpleFunctionSymbol debugHook(IrPluginContext context, String name) {
        return context.referenceFunctions(new CallableId(new FqName("godot.binding"), Name.identifier(name)))
            .stream().findFirst().orElseThrow();
    }

    private record Site(int offset, int line, String prefix) {}

    private record SourcePosition(int line, int column) {}

    private record SourceLambdaParameter(boolean destructured, List<String> names) {}

    private record SourceLambdaSignature(int arrowLine, List<SourceLambdaParameter> parameters) {
        static Map<SourcePosition, SourceLambdaSignature> read(Path source) throws IOException {
            var signatures = source.resolveSibling(source.getFileName() + ".lambda-signatures");
            if (!Files.isRegularFile(signatures)) return Map.of();
            var rows = Files.readAllLines(signatures);
            if (rows.isEmpty()) return Map.of();
            try {
                var digest = MessageDigest.getInstance("SHA-256");
                if (!rows.get(0).equals(HexFormat.of().formatHex(digest.digest(Files.readAllBytes(source))))) return Map.of();
            } catch (NoSuchAlgorithmException failure) {
                throw new IllegalStateException(failure);
            }

            var result = new HashMap<SourcePosition, SourceLambdaSignature>();
            try {
                for (String row : rows.subList(1, rows.size())) {
                    var fields = row.split("\t", -1);
                    if (fields.length < 3) return Map.of();
                    var position = new SourcePosition(Integer.parseInt(fields[0]), Integer.parseInt(fields[1]));
                    int arrow = Integer.parseInt(fields[2]);
                    if (position.line() < 0 || position.column() < 0 || arrow < -1 ||
                        arrow >= 0 && arrow < position.line() || arrow < 0 && fields.length != 3) return Map.of();
                    var parameters = new ArrayList<SourceLambdaParameter>();
                    for (int i = 3; i < fields.length; i++) {
                        var field = fields[i];
                        if (field.isEmpty() || (field.charAt(0) != 'p' && field.charAt(0) != 'd')) return Map.of();
                        var names = new ArrayList<String>();
                        for (String encoded : field.substring(1).split(",", -1)) {
                            var name = new String(Base64.getUrlDecoder().decode(encoded), StandardCharsets.UTF_8);
                            if (name.isEmpty() || name.indexOf(0) >= 0 || name.indexOf('\n') >= 0 ||
                                name.indexOf('\r') >= 0) return Map.of();
                            names.add(name);
                        }
                        boolean destructured = field.charAt(0) == 'd';
                        if (!destructured && names.size() != 1) return Map.of();
                        parameters.add(new SourceLambdaParameter(destructured, List.copyOf(names)));
                    }
                    if (result.put(position, new SourceLambdaSignature(arrow, List.copyOf(parameters))) != null) return Map.of();
                }
            } catch (IllegalArgumentException failure) {
                return Map.of();
            }
            return Map.copyOf(result);
        }
    }

    private record SplitOperandToken(SourcePosition operator, SourcePosition operand,
                                     IrStatementOrigin origin, SourcePosition leftEnd) {}

    private record InfixOperandToken(SourcePosition receiverEnd, SourcePosition operator, SourcePosition operand,
                                     String spelling, boolean grouped) {}

    private record TypeOperandToken(IrTypeOperator operation, SourcePosition type) {}

    private record IndexOperandToken(SourcePosition receiverEnd, SourcePosition group) {}

    private record TransferOperandToken(SourcePosition source, IElementType keyword) {}

    private static final class TransferGroups {
        private enum Stage { OPERAND, LABEL, LABELED_OPERAND, OPEN_GROUP }

        private final Map<SourcePosition, TransferOperandToken> operands = new HashMap<>();
        private SourcePosition transfer;
        private Stage stage;
        private boolean acceptsLabel;

        void accept(IElementType token, SourcePosition position) {
            if (transfer != null) {
                if (stage == Stage.OPERAND && acceptsLabel && token == KtTokens.AT &&
                    position.line() == transfer.line() && position.column() == transfer.column() + "return".length()) {
                    stage = Stage.LABEL;
                    return;
                }
                if (stage == Stage.LABEL && token == KtTokens.IDENTIFIER && position.line() == transfer.line()) {
                    stage = Stage.LABELED_OPERAND;
                    return;
                }
                if (stage != Stage.LABEL && token == KtTokens.LPAR) {
                    stage = Stage.OPEN_GROUP;
                    return;
                }
                if (stage == Stage.OPEN_GROUP && position.line() > transfer.line())
                    operands.put(transfer, new TransferOperandToken(position, token));
                transfer = null;
            }
            if (token == KtTokens.RETURN_KEYWORD || token == KtTokens.THROW_KEYWORD) {
                transfer = position;
                stage = Stage.OPERAND;
                acceptsLabel = token == KtTokens.RETURN_KEYWORD;
            }
        }
    }

    private static final class IndexGroups {
        private record Delimiter(IElementType close, SourcePosition receiverEnd) {}

        private final ArrayDeque<Delimiter> delimiters = new ArrayDeque<>();
        private final Map<SourcePosition, IndexOperandToken> operands = new HashMap<>();
        private SourcePosition receiverEnd;
        private SourcePosition separator;
        private SourcePosition group;

        void accept(IElementType token, SourcePosition position, int previousEndColumn) {
            if (receiverEnd != null) {
                if (token == KtTokens.LPAR) {
                    if (group == null) group = position;
                } else {
                    if (group != null && group.line() > separator.line()) {
                        var proof = new IndexOperandToken(receiverEnd, group);
                        operands.put(group, proof);
                        operands.put(position, proof);
                    }
                    receiverEnd = null;
                    group = null;
                }
            }

            if (token == KtTokens.LBRACKET) {
                var end = previousEndColumn < 0 ? null : new SourcePosition(position.line(), previousEndColumn);
                delimiters.push(new Delimiter(KtTokens.RBRACKET, end));
                beginIndex(position);
            } else if (token == KtTokens.COMMA && !delimiters.isEmpty() &&
                       delimiters.peek().close() == KtTokens.RBRACKET) {
                beginIndex(position);
            } else if (token == KtTokens.LPAR) {
                delimiters.push(new Delimiter(KtTokens.RPAR, null));
            } else if (token == KtTokens.LBRACE) {
                delimiters.push(new Delimiter(KtTokens.RBRACE, null));
            } else if (token == KtTokens.LONG_TEMPLATE_ENTRY_START) {
                delimiters.push(new Delimiter(KtTokens.LONG_TEMPLATE_ENTRY_END, null));
            } else if (token == KtTokens.RBRACKET || token == KtTokens.RPAR || token == KtTokens.RBRACE ||
                       token == KtTokens.LONG_TEMPLATE_ENTRY_END) {
                if (!delimiters.isEmpty() && delimiters.peek().close() == token) delimiters.pop();
                else delimiters.clear();
            }
        }

        private void beginIndex(SourcePosition position) {
            receiverEnd = delimiters.peek().receiverEnd();
            separator = position;
            group = null;
        }
    }

    private static final class WhenSubjectPrefix {
        private enum Part { START, BINDING_NAME, SEPARATOR, TYPE, INITIALIZER }
        private Part part = Part.START;
        private final ArrayDeque<IElementType> typeClosers = new ArrayDeque<>();
        private boolean sawTypeName;

        boolean advance(IElementType token) {
            part = switch (part) {
                case START -> token == KtTokens.VAL_KEYWORD ? Part.BINDING_NAME : null;
                case BINDING_NAME -> token == KtTokens.IDENTIFIER ? Part.SEPARATOR : null;
                case SEPARATOR -> token == KtTokens.COLON ? Part.TYPE :
                    token == KtTokens.EQ ? Part.INITIALIZER : null;
                case TYPE -> advanceType(token);
                case INITIALIZER -> null;
            };
            return part != null;
        }

        // The compiler has already accepted the subject type. This lexical scan only finds
        // its outer '=' and stops if a delimiter cannot be accounted for. The initializer
        // must still match the exact IR operand coordinate before a breakpoint can be emitted.
        private Part advanceType(IElementType token) {
            if (token == KtTokens.EQ) {
                return sawTypeName && typeClosers.isEmpty() ? Part.INITIALIZER : null;
            }
            if (token == KtTokens.LT || token == KtTokens.LPAR) {
                typeClosers.push(token == KtTokens.LT ? KtTokens.GT : KtTokens.RPAR);
                return Part.TYPE;
            }
            if (token == KtTokens.GT || token == KtTokens.RPAR) {
                return token == typeClosers.pollFirst() ? Part.TYPE : null;
            }
            if (token == KtTokens.IDENTIFIER) {
                sawTypeName = true;
                return Part.TYPE;
            }
            if (token == KtTokens.DOT || token == KtTokens.QUEST || token == KtTokens.ARROW ||
                token == KtTokens.SUSPEND_KEYWORD || token == KtTokens.AND) return Part.TYPE;
            if (token == KtTokens.COLON) return typeClosers.peekFirst() == KtTokens.RPAR ? Part.TYPE : null;
            if (token == KtTokens.IN_KEYWORD || token == KtTokens.OUT_KEYWORD || token == KtTokens.MUL)
                return typeClosers.peekFirst() == KtTokens.GT ? Part.TYPE : null;
            return token == KtTokens.COMMA && !typeClosers.isEmpty() ? Part.TYPE : null;
        }

        boolean startsExpression(IElementType token) {
            return part == Part.INITIALIZER || part == Part.START && token != KtTokens.VAL_KEYWORD;
        }

        void beginExpression() {
            part = Part.INITIALIZER;
        }
    }

    private record SplitOperators(Map<Integer, Integer> selectors, Map<Integer, Integer> elvisFallbacks,
                                  Map<Integer, Integer> leadingTokens,
                                  Set<Integer> trailingIndexOpeners, BitSet statementHookLines,
                                  Set<SourcePosition> authoredConditionHeaders,
                                  Map<SourcePosition, Set<SourcePosition>> authoredWhenSubjects,
                                  Set<SourcePosition> authoredLoopConditions,
                                  Set<SourcePosition> destructuringHeaders,
                                  Map<SourcePosition, SplitOperandToken> operatorOperands,
                                  Map<SourcePosition, InfixOperandToken> infixOperands,
                                  Map<SourcePosition, TypeOperandToken> typeOperands,
                                  Map<SourcePosition, IndexOperandToken> indexOperands,
                                  Map<SourcePosition, TransferOperandToken> transferOperands,
                                  Map<SourcePosition, SourcePosition> templateOperands) {
        private static final Map<IElementType, IrTypeOperator> TYPE_OPERATORS = Map.of(
            KtTokens.AS_KEYWORD, IrTypeOperator.CAST,
            KtTokens.AS_SAFE, IrTypeOperator.SAFE_CAST,
            KtTokens.IS_KEYWORD, IrTypeOperator.INSTANCEOF,
            KtTokens.NOT_IS, IrTypeOperator.NOT_INSTANCEOF
        );
        private static final Map<IElementType, IrStatementOrigin> SPLIT_OPERATOR_ORIGINS = Map.ofEntries(
            Map.entry(KtTokens.ANDAND, IrStatementOrigin.Companion.getANDAND()),
            Map.entry(KtTokens.OROR, IrStatementOrigin.Companion.getOROR()),
            Map.entry(KtTokens.IN_KEYWORD, IrStatementOrigin.Companion.getIN()),
            Map.entry(KtTokens.NOT_IN, IrStatementOrigin.Companion.getNOT_IN()),
            Map.entry(KtTokens.RANGE, IrStatementOrigin.Companion.getRANGE()),
            Map.entry(KtTokens.RANGE_UNTIL, IrStatementOrigin.Companion.getRANGE_UNTIL()),
            Map.entry(KtTokens.LT, IrStatementOrigin.Companion.getLT()),
            Map.entry(KtTokens.GT, IrStatementOrigin.Companion.getGT()),
            Map.entry(KtTokens.LTEQ, IrStatementOrigin.Companion.getLTEQ()),
            Map.entry(KtTokens.GTEQ, IrStatementOrigin.Companion.getGTEQ()),
            Map.entry(KtTokens.EQEQ, IrStatementOrigin.Companion.getEQEQ()),
            Map.entry(KtTokens.EXCLEQ, IrStatementOrigin.Companion.getEXCLEQ()),
            Map.entry(KtTokens.EQEQEQ, IrStatementOrigin.Companion.getEQEQEQ()),
            Map.entry(KtTokens.EXCLEQEQEQ, IrStatementOrigin.Companion.getEXCLEQEQ()),
            Map.entry(KtTokens.EQ, IrStatementOrigin.Companion.getEQ()),
            Map.entry(KtTokens.PLUS, IrStatementOrigin.Companion.getPLUS()),
            Map.entry(KtTokens.MINUS, IrStatementOrigin.Companion.getMINUS()),
            Map.entry(KtTokens.MUL, IrStatementOrigin.Companion.getMUL()),
            Map.entry(KtTokens.DIV, IrStatementOrigin.Companion.getDIV()),
            Map.entry(KtTokens.EXCL, IrStatementOrigin.Companion.getEXCL()),
            Map.entry(KtTokens.PLUSPLUS, IrStatementOrigin.Companion.getPREFIX_INCR()),
            Map.entry(KtTokens.MINUSMINUS, IrStatementOrigin.Companion.getPREFIX_DECR()),
            Map.entry(KtTokens.PERC, IrStatementOrigin.Companion.getPERC()),
            Map.entry(KtTokens.PLUSEQ, IrStatementOrigin.Companion.getPLUSEQ()),
            Map.entry(KtTokens.MINUSEQ, IrStatementOrigin.Companion.getMINUSEQ()),
            Map.entry(KtTokens.MULTEQ, IrStatementOrigin.Companion.getMULTEQ()),
            Map.entry(KtTokens.DIVEQ, IrStatementOrigin.Companion.getDIVEQ()),
            Map.entry(KtTokens.PERCEQ, IrStatementOrigin.Companion.getPERCEQ())
        );

        private static final String STATEMENT_HOOK = "godot.binding.ScriptBreaks.line";

        static SplitOperators read(List<String> lines) {
            var statementHookLines = new BitSet(lines.size());
            var selectors = new HashMap<Integer, Integer>();
            var elvisFallbacks = new HashMap<Integer, Integer>();
            var leadingTokens = new HashMap<Integer, Integer>();
            var trailingIndexOpeners = new HashSet<Integer>();
            var authoredConditionHeaders = new HashSet<SourcePosition>();
            var authoredWhenSubjects = new HashMap<SourcePosition, Set<SourcePosition>>();
            var authoredLoopConditions = new HashSet<SourcePosition>();
            var destructuringHeaders = new HashSet<SourcePosition>();
            var operatorOperands = new HashMap<SourcePosition, SplitOperandToken>();
            var infixOperands = new HashMap<SourcePosition, InfixOperandToken>();
            var typeOperands = new HashMap<SourcePosition, TypeOperandToken>();
            var indexGroups = new IndexGroups();
            var transferGroups = new TransferGroups();
            var templateOperands = new HashMap<SourcePosition, SourcePosition>();
            var text = String.join("\n", lines);
            var lexer = new KotlinLexer();
            lexer.start(text);
            int line = 0;
            int lineStart = 0;
            int lineEnd = text.indexOf('\n');
            int operatorLine = -1;
            int operatorEnd = -1;
            Map<Integer, Integer> pending = null;
            SourcePosition pendingWhen = null;
            SourcePosition openedWhen = null;
            WhenSubjectPrefix whenPrefix = null;
            SourcePosition pendingWhile = null;
            SourcePosition openedWhile = null;
            SourcePosition pendingBinding = null;
            SourcePosition pendingSplitOperator = null;
            SourcePosition groupedOperand = null;
            IrStatementOrigin pendingOrigin = null;
            SourcePosition pendingReceiverEnd = null;
            String pendingSpelling = null;
            SourcePosition pendingTypeOperator = null;
            SourcePosition pendingTemplateEntry = null;
            IrTypeOperator pendingTypeOperation = null;
            int previousTokenEnd = -1;
            for (var token = lexer.getTokenType(); token != null; lexer.advance(), token = lexer.getTokenType()) {
                int start = lexer.getTokenStart();
                while (lineEnd >= 0 && lineEnd < start) {
                    line++;
                    lineStart = lineEnd + 1;
                    lineEnd = text.indexOf('\n', lineStart);
                }
                // A real argument-list opener distinguishes source hooks from identical bytes
                // inside comments, ordinary strings, raw strings and short string templates.
                if (token == KtTokens.LPAR) {
                    int nameStart = start - STATEMENT_HOOK.length();
                    if (nameStart >= lineStart && text.startsWith(STATEMENT_HOOK, nameStart) &&
                        (nameStart == lineStart || !Character.isJavaIdentifierPart(text.codePointBefore(nameStart))))
                        statementHookLines.set(line);
                }
                if (start < operatorEnd || KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(token)) continue;
                int column = start - lineStart;
                leadingTokens.putIfAbsent(line, column);
                var position = new SourcePosition(line, column);
                if (token == KtTokens.LONG_TEMPLATE_ENTRY_START || token == KtTokens.SHORT_TEMPLATE_ENTRY_START) {
                    pendingTemplateEntry = position;
                } else if (pendingTemplateEntry != null && token != KtTokens.LPAR) {
                    // The resolved template's opening quote determines whether this is a later
                    // line, including a raw string's short or braced entry on one authored line.
                    templateOperands.put(position, pendingTemplateEntry);
                    pendingTemplateEntry = null;
                }
                if (pendingSplitOperator != null) {
                    if (token == KtTokens.LPAR) {
                        if (groupedOperand == null) groupedOperand = position;
                    } else {
                        // The IR may start at either the opening group or its first inner token.
                        // Prefer the authored opener unless it is still on the operator's line.
                        var operand = groupedOperand != null && groupedOperand.line() > pendingSplitOperator.line()
                            ? groupedOperand : position;
                        if (operand.line() > pendingSplitOperator.line()) {
                            if (pendingOrigin != null) {
                                var proof = new SplitOperandToken(pendingSplitOperator, operand, pendingOrigin, pendingReceiverEnd);
                                operatorOperands.put(position, proof);
                                if (groupedOperand != null) operatorOperands.put(groupedOperand, proof);
                            } else {
                                var proof = new InfixOperandToken(pendingReceiverEnd, pendingSplitOperator, operand,
                                    pendingSpelling, groupedOperand != null);
                                infixOperands.put(position, proof);
                                if (groupedOperand != null) infixOperands.put(groupedOperand, proof);
                            }
                        }
                        pendingSplitOperator = null;
                        groupedOperand = null;
                    }
                }
                boolean elvis = token == KtTokens.QUEST && text.startsWith("?:", start);
                var origin = elvis ? IrStatementOrigin.Companion.getELVIS() : SPLIT_OPERATOR_ORIGINS.get(token);
                if (origin != null) {
                    pendingSplitOperator = position;
                    pendingOrigin = origin;
                    pendingReceiverEnd = previousTokenEnd < lineStart
                        ? null : new SourcePosition(line, previousTokenEnd - lineStart);
                } else if (token == KtTokens.IDENTIFIER && previousTokenEnd >= lineStart) {
                    pendingSplitOperator = position;
                    pendingOrigin = null;
                    pendingReceiverEnd = new SourcePosition(line, previousTokenEnd - lineStart);
                    pendingSpelling = text.substring(start, lexer.getTokenEnd());
                }
                if (pendingTypeOperator != null) {
                    if (token == KtTokens.IDENTIFIER || token == KtTokens.LPAR)
                        typeOperands.put(pendingTypeOperator, new TypeOperandToken(pendingTypeOperation, position));
                    pendingTypeOperator = null;
                }
                var typeOperation = TYPE_OPERATORS.get(token);
                if (typeOperation != null) {
                    pendingTypeOperator = position;
                    pendingTypeOperation = typeOperation;
                }
                indexGroups.accept(token, position, previousTokenEnd - lineStart);
                transferGroups.accept(token, position);
                previousTokenEnd = lexer.getTokenEnd();
                // A subjectless when starts with a brace. Exclude subjectful
                // comparisons even when the condition reuses an authored offset.
                if (pendingWhen != null && token == KtTokens.LBRACE) authoredConditionHeaders.add(pendingWhen);
                if (openedWhen != null) {
                    if (whenPrefix.startsExpression(token)) {
                        // Kotlin IR can omit authored parentheses. Keep their positions and the first inner token.
                        whenPrefix.beginExpression();
                        if (line > openedWhen.line())
                            authoredWhenSubjects.computeIfAbsent(openedWhen, ignored -> new HashSet<>()).add(position);
                        if (token != KtTokens.LPAR) openedWhen = null;
                    } else {
                        // A bound subject begins after its complete optional type, never on a type line.
                        if (!whenPrefix.advance(token)) openedWhen = null;
                    }
                }
                if (pendingWhen != null && token == KtTokens.LPAR) {
                    openedWhen = pendingWhen;
                    whenPrefix = new WhenSubjectPrefix();
                }
                pendingWhen = token == KtTokens.WHEN_KEYWORD ? position : null;
                if (token == KtTokens.IF_KEYWORD) authoredConditionHeaders.add(position);
                if (openedWhile != null && line > openedWhile.line()) authoredLoopConditions.add(position);
                if (pendingWhile != null && token == KtTokens.LPAR) openedWhile = pendingWhile;
                else if (token != KtTokens.LPAR) openedWhile = null;
                pendingWhile = token == KtTokens.WHILE_KEYWORD ? position : null;
                if (pendingBinding != null && token == KtTokens.LPAR) destructuringHeaders.add(pendingBinding);
                pendingBinding = token == KtTokens.VAL_KEYWORD || token == KtTokens.VAR_KEYWORD ? position : null;
                if (token == KtTokens.LBRACKET) trailingIndexOpeners.add(line);
                else trailingIndexOpeners.remove(line);
                if (pending != null && line > operatorLine) pending.put(line, start - lineStart);
                pending = null;
                // The lexer emits '?' and the punctuation of a safe call or Elvis separately.
                // Match them only when adjacent, then wait for the next nontrivia token.
                if (elvis) {
                    pending = elvisFallbacks;
                    operatorEnd = start + 2;
                } else if (token == KtTokens.DOT || token == KtTokens.QUEST && text.startsWith("?.", start)) {
                    pending = selectors;
                    operatorEnd = start + (token == KtTokens.DOT ? 1 : 2);
                }
                if (pending != null) operatorLine = line;
            }
            return new SplitOperators(selectors, elvisFallbacks, leadingTokens, trailingIndexOpeners, statementHookLines,
                authoredConditionHeaders,
                authoredWhenSubjects, authoredLoopConditions, destructuringHeaders, operatorOperands, infixOperands,
                typeOperands, indexGroups.operands, transferGroups.operands, templateOperands);
        }
    }

    @SuppressWarnings({"deprecation", "unchecked"})
    private static final class Continuations extends IrElementTransformerVoid {
        private static final Pattern NAMED = Pattern.compile("[\\p{L}_][\\p{L}\\p{N}_]*\\s*=");
        private static final Pattern GROUPED_BODY = Pattern.compile("(?:^|->|\\belse|\\bdo|\\))\\s*\\(\\s*$");
        private static final Pattern CONSTRUCTOR_QUALIFIER = Pattern.compile("(?:[\\p{L}_][\\p{L}\\p{N}_]*\\.)+");
        private static final Pattern INDEX_TEMPORARY = Pattern.compile("<index_[0-9]+>");
        private static final Set<IrStatementOrigin> INDEXED_UPDATES = Set.of(
            IrStatementOrigin.Companion.getPLUSEQ(), IrStatementOrigin.Companion.getMINUSEQ(),
            IrStatementOrigin.Companion.getMULTEQ(), IrStatementOrigin.Companion.getDIVEQ(),
            IrStatementOrigin.Companion.getPERCEQ(),
            IrStatementOrigin.Companion.getPREFIX_INCR(), IrStatementOrigin.Companion.getPREFIX_DECR(),
            IrStatementOrigin.Companion.getPOSTFIX_INCR(), IrStatementOrigin.Companion.getPOSTFIX_DECR()
        );
        private static final Set<IrStatementOrigin> ARITHMETIC_OPERATORS = Set.of(
            IrStatementOrigin.Companion.getPLUS(), IrStatementOrigin.Companion.getMINUS(),
            IrStatementOrigin.Companion.getMUL(), IrStatementOrigin.Companion.getDIV(),
            IrStatementOrigin.Companion.getPERC()
        );
        private final IrPluginContext context;
        private final IrSimpleFunctionSymbol hook;
        private final IrSimpleFunctionSymbol localsHook;
        private final IrSimpleFunctionSymbol activeHook;
        private final IrSimpleFunctionSymbol saveScope;
        private final IrSimpleFunctionSymbol captureFrame;
        private final IrSimpleFunctionSymbol saveStoredScope;
        private final IrSimpleFunctionSymbol beginStoredCallback;
        private final IrSimpleFunctionSymbol restoreScope;
        private final IrSimpleFunctionSymbol positionScope;
        private final IrSimpleFunctionSymbol refreshWriteback;
        private final IrSimpleFunctionSymbol bindEngineRest;
        private final IrSimpleFunctionSymbol beginAccessor;
        private final IrSimpleFunctionSymbol endAuthoredFrame;
        private final IrSimpleFunctionSymbol inAccessor;
        private final IrSimpleFunctionSymbol beginDirectMethod;
        private final IrSimpleFunctionSymbol beginMemberOperator;
        private final IrSimpleFunctionSymbol inMemberOperator;
        private final Set<IrFunction> workerJobs = java.util.Collections.newSetFromMap(new IdentityHashMap<>());
        private IrFunction workerJob;
        private final Map<IrFunction, IrVariable> storedCallbackOwners = new IdentityHashMap<>();
        private final Set<IrFile> scriptFiles;
        private final IrFileEntry entry;
        private final List<String> lines;
        private final String source;
        private final SplitOperators splitOperators;
        private final Map<SourcePosition, SourceLambdaSignature> sourceLambdaSignatures;
        private Scope scope;
        private IrFunction frameFunction;
        private IrFunction namedLocalBody;
        private List<IrFunction> inlineFrameBodies = List.of();
        private List<IrFunction> scopedResultBodies = List.of();
        private IrBlock scopedCallbackBlock;
        private Map<Name, IrValueDeclaration> collectionComponents = Map.of();
        private Set<Name> hiddenInlineBindings = Set.of();
        private Map<Name, IrVariable> liveScalars = Map.of();
        private Map<Name, IrVariable> catchBindings = Map.of();
        private Set<IrValueSymbol> authoredWhenSubjects = Set.of();

        Continuations(IrPluginContext context, IrSimpleFunctionSymbol hook, IrSimpleFunctionSymbol localsHook,
                      IrSimpleFunctionSymbol activeHook, IrSimpleFunctionSymbol saveScope,
                      IrSimpleFunctionSymbol captureFrame, IrSimpleFunctionSymbol saveStoredScope,
                      IrSimpleFunctionSymbol beginStoredCallback, IrSimpleFunctionSymbol restoreScope, IrSimpleFunctionSymbol beginAccessor,
                      IrSimpleFunctionSymbol endAuthoredFrame, IrSimpleFunctionSymbol inAccessor,
                      IrSimpleFunctionSymbol beginDirectMethod,
                      IrSimpleFunctionSymbol beginMemberOperator, IrSimpleFunctionSymbol inMemberOperator,
                      IrSimpleFunctionSymbol positionScope, IrSimpleFunctionSymbol refreshWriteback,
                      IrSimpleFunctionSymbol bindEngineRest,
                      Set<IrFile> scriptFiles, IrFileEntry entry,
                      List<String> lines, Map<SourcePosition, SourceLambdaSignature> sourceLambdaSignatures,
                      String source) {
            this.context = context;
            this.hook = hook;
            this.localsHook = localsHook;
            this.activeHook = activeHook;
            this.saveScope = saveScope;
            this.captureFrame = captureFrame;
            this.saveStoredScope = saveStoredScope;
            this.beginStoredCallback = beginStoredCallback;
            this.restoreScope = restoreScope;
            this.positionScope = positionScope;
            this.refreshWriteback = refreshWriteback;
            this.bindEngineRest = bindEngineRest;
            this.beginAccessor = beginAccessor;
            this.endAuthoredFrame = endAuthoredFrame;
            this.inAccessor = inAccessor;
            this.beginDirectMethod = beginDirectMethod;
            this.beginMemberOperator = beginMemberOperator;
            this.inMemberOperator = inMemberOperator;
            this.scriptFiles = scriptFiles;
            this.entry = entry;
            this.lines = lines;
            this.sourceLambdaSignatures = sourceLambdaSignatures;
            this.source = source;
            splitOperators = SplitOperators.read(lines);
        }

        // These final math values can be captured without retaining an engine identity or traversing a container.
        private static final Set<FqName> ACCESSOR_MATH_TYPES = Set.of(
            new FqName("godot.scripting.Vector2"), new FqName("godot.scripting.Vector2i"),
            new FqName("godot.scripting.Vector3"), new FqName("godot.scripting.Vector3i"),
            new FqName("godot.scripting.Vector4"), new FqName("godot.scripting.Vector4i"),
            new FqName("godot.scripting.Rect2"), new FqName("godot.scripting.Rect2i"),
            new FqName("godot.scripting.Color"), new FqName("godot.scripting.Quaternion"),
            new FqName("godot.scripting.Plane"), new FqName("godot.scripting.AABB"),
            new FqName("godot.scripting.Transform2D"), new FqName("godot.scripting.Basis"),
            new FqName("godot.scripting.Transform3D"), new FqName("godot.scripting.Projection"));

        // RID, Signal and the admitted object wrappers use non-owning identities.
        // Callable arguments are described as text; packed wrappers use detached value snapshots.
        private static final Set<FqName> ACCESSOR_ARGUMENT_TYPES = Set.of(
            new FqName("godot.scripting.StringName"), new FqName("godot.scripting.NodePath"),
            new FqName("godot.scripting.RID"), new FqName("godot.scripting.GodotSignal"),
            new FqName("godot.scripting.Callable"), new FqName("godot.scripting.GodotObject"),
            new FqName("godot.scripting.Node"), new FqName("godot.scripting.Node2D"),
            new FqName("godot.scripting.RefCounted"), new FqName("godot.api.Resource"));

        // These closed value wrappers contain text or a borrowed numeric RID, never a live object reference.
        private static final Set<FqName> DETACHED_GODOT_VALUE_TYPES = Set.of(
            new FqName("godot.scripting.StringName"), new FqName("godot.scripting.NodePath"),
            new FqName("godot.scripting.RID"));

        private static final Set<FqName> PACKED_ARGUMENT_TYPES = Set.of(
            new FqName("godot.scripting.PackedByteArray"),
            new FqName("godot.scripting.PackedInt32Array"),
            new FqName("godot.scripting.PackedInt64Array"),
            new FqName("godot.scripting.PackedFloat32Array"),
            new FqName("godot.scripting.PackedFloat64Array"),
            new FqName("godot.scripting.PackedStringArray"),
            new FqName("godot.scripting.PackedVector2Array"),
            new FqName("godot.scripting.PackedVector3Array"),
            new FqName("godot.scripting.PackedVector4Array"),
            new FqName("godot.scripting.PackedColorArray"));

        // These detached formals use a frame whose locals store opaque IDs for live objects.
        private static final Set<FqName> DETACHED_OBJECT_ARGUMENT_TYPES = Set.of(
            new FqName("godot.scripting.GodotObject"), new FqName("godot.scripting.Node"),
            new FqName("godot.scripting.Node2D"), new FqName("godot.scripting.RefCounted"));

        private boolean insidePropertyAccessor;
        private record AccessorFrame(IrValueParameter receiver, String label, Site start, Site end,
                                     IrValueParameter setterArgument, IrValueParameter valueReceiver,
                                     boolean mainThreadOnly, int exportedGetterStart) {}
        private AccessorFrame accessorHookFrame;
        private boolean insideMemberOperator;
        private IrVariable memberOperatorFrameToken;

        @Override public IrStatement visitFunction(IrFunction function) {
            var body = function.getBody();
            if (body == null) return function;
            var enclosingJob = workerJob;
            if (workerJobs.remove(function)) workerJob = function;
            var enclosingScope = scope;
            var enclosingFrame = frameFunction;
            var enclosingNamedLocal = namedLocalBody;
            boolean enclosingAccessor = insidePropertyAccessor;
            boolean enclosingMemberOperator = insideMemberOperator;
            var enclosingOperatorToken = memberOperatorFrameToken;
            var previousAccessorFrame = accessorHookFrame;
            var ownAccessorFrame = accessorFrame(function, body);
            boolean localToAccessor = enclosingAccessor && enclosingScope != null &&
                function.getParent() == enclosingScope.getScopeOwnerSymbol().getOwner();
            insidePropertyAccessor = function instanceof IrSimpleFunction accessor &&
                accessor.getCorrespondingPropertySymbol() != null || localToAccessor;
            accessorHookFrame = ownAccessorFrame;
            if (localToAccessor && ownAccessorFrame == null && inlineFrameBodies.contains(function)) {
                // The immediate inline body cannot escape this invocation. Its hooks use
                // the accessor receiver and its frame identity, including nested inline bodies.
                accessorHookFrame = previousAccessorFrame;
            }
            var enclosingScalars = liveScalars;
            var enclosingComponents = collectionComponents;
            var enclosingHiddenBindings = hiddenInlineBindings;
            var enclosingCatchBindings = catchBindings;
            collectionComponents = Map.of();
            hiddenInlineBindings = Set.of();
            scope = new Scope(function.getSymbol());
            var memberOperator = privateMemberOperator(function);
            boolean localToOperator = enclosingMemberOperator && enclosingScope != null &&
                function.getParent() == enclosingScope.getScopeOwnerSymbol().getOwner();
            insideMemberOperator = memberOperator != null || localToOperator;
            var ownOperatorToken = memberOperator == null ? null : memberOperatorToken(memberOperator, body);
            memberOperatorFrameToken = localToOperator && inlineFrameBodies.contains(function)
                ? enclosingOperatorToken : ownOperatorToken;
            namedLocalBody = null;
            if (enclosingScope != null && enclosingFrame != null && function instanceof IrSimpleFunction local &&
                local.getVisibility() == DescriptorVisibilities.LOCAL && !local.getName().isSpecial() &&
                local.getParent() == enclosingScope.getScopeOwnerSymbol().getOwner() &&
                local.getOrigin() == IrDeclarationOrigin.Companion.getLOCAL_FUNCTION()) {
                // The runtime still reports the enclosing engine frame. Use the captured
                // IR symbols rather than the snapshot last saved by its caller.
                namedLocalBody = function;
                liveScalars = capturedScalars(function, enclosingScalars);
                collectionComponents = new LinkedHashMap<>();
                hiddenInlineBindings = new LinkedHashSet<>();
                catchBindings = Map.of();
                for (var parameter : function.getParameters()) {
                    var name = parameter.getName();
                    liveScalars.remove(name);
                    if (parameter.getKind() != IrParameterKind.Regular || name.isSpecial()) continue;
                    if (isDebuggerScalar(parameter.getType())) collectionComponents.put(name, parameter);
                    else hiddenInlineBindings.add(name);
                }
            } else if (inlineFrameBodies.contains(function)) {
                var captures = new LinkedHashMap<>(enclosingScalars);
                // The statement snapshot uses the lambda binding for a shadowed name.
                // Refreshing from the caller's symbol would overwrite that argument.
                for (var parameter : function.getParameters()) captures.remove(parameter.getName());
                // Immediate callbacks can read their own scalar parameters
                // before any statement establishes the lexical snapshot.
                var bindings = new LinkedHashMap<>(enclosingComponents);
                var hidden = new LinkedHashSet<>(enclosingHiddenBindings);
                for (var parameter : function.getParameters()) {
                    var name = parameter.getName();
                    bindings.remove(name);
                    if (parameter.getKind() != IrParameterKind.Regular || name.isSpecial()) continue;
                    if (isDebuggerScalar(parameter.getType())) {
                        bindings.put(name, parameter);
                        hidden.remove(name);
                    } else {
                        // The shared caller frame may still hold a scalar under this name.
                        hidden.add(name);
                    }
                }
                hiddenInlineBindings = hidden;
                collectionComponents = bindings;
                if (!catchBindings.isEmpty()) {
                    var inherited = new LinkedHashMap<>(catchBindings);
                    for (var parameter : function.getParameters()) inherited.remove(parameter.getName());
                    catchBindings = inherited;
                }
                liveScalars = captures;
            } else {
                frameFunction = accessorHookFrame == null && function.getName().isSpecial() ? null : function;
                liveScalars = Map.of();
                catchBindings = Map.of();
            }
            // The saved runtime state belongs to this synchronous call's stack frame.
            // A suspendable callback may yield without executing finally.
            boolean scopedStoredLambda = function != workerJob && !insidePropertyAccessor && !inlineFrameBodies.contains(function) &&
                enclosingScope != null && enclosingFrame != null && function instanceof IrSimpleFunction local &&
                !local.isSuspend() && local.getVisibility() == DescriptorVisibilities.LOCAL &&
                local.getOrigin() == IrDeclarationOrigin.Companion.getLOCAL_FUNCTION_FOR_LAMBDA() &&
                local.getParent() == enclosingScope.getScopeOwnerSymbol().getOwner() &&
                body instanceof IrBlockBody callbackBody && canIsolateStoredBody(local, callbackBody);
            var enclosingResult = scopedCallbackBlock;
            try {
                if (body instanceof IrBlockBody block && frameFunction != null) {
                    if (inlineFrameBodies.contains(function)) {
                        var destructured = destructuredUnitBody(function, block);
                        if (destructured != null) scopedCallbackBlock = destructured;
                    }
                    transformScopedStatements(block.getStatements(), false, scopedResultBodies.contains(function) ? function : null);
                    if (inlineFrameBodies.contains(function)) isolateStatementSnapshot(block, frameFunction, null);
                    var ownerIdentity = storedCallbackOwners.remove(function);
                    if (ownerIdentity != null) block.getStatements().add(0, ownerIdentity);
                    bindEngineRest(function, block);
                } else {
                    body.transformChildren(this, null);
                    if (scopedStoredLambda && body instanceof IrBlockBody block)
                        isolateStatementSnapshot(block, enclosingFrame, (IrSimpleFunction) function);
                }
                if (ownAccessorFrame != null && body instanceof IrBlockBody block)
                    wrapAccessor(block, ownAccessorFrame);
                if (ownOperatorToken != null && body instanceof IrBlockBody block)
                    wrapOwnedBody(block, ownOperatorToken, ownOperatorToken.getStartOffset(), block.getEndOffset());
            } finally {
                workerJob = enclosingJob;
                scopedCallbackBlock = enclosingResult;
                collectionComponents = enclosingComponents;
                hiddenInlineBindings = enclosingHiddenBindings;
                liveScalars = enclosingScalars;
                catchBindings = enclosingCatchBindings;
                frameFunction = enclosingFrame;
                namedLocalBody = enclosingNamedLocal;
                insidePropertyAccessor = enclosingAccessor;
                accessorHookFrame = previousAccessorFrame;
                insideMemberOperator = enclosingMemberOperator;
                memberOperatorFrameToken = enclosingOperatorToken;
                scope = enclosingScope;
            }
            return function;
        }

        private void bindEngineRest(IrFunction function, IrBlockBody block) {
            if (!(function instanceof IrSimpleFunction method) ||
                method.getVisibility() != DescriptorVisibilities.PUBLIC || method.isInline() || method.isSuspend() ||
                method.getCorrespondingPropertySymbol() != null || method.getName().isSpecial()) return;
            var receiver = method.getDispatchReceiverParameter();
            if (receiver == null || !isClassOrDerivedFrom(receiver.getType(), "godot.scripting.GodotScript")) return;
            var rest = method.getParameters().stream()
                .filter(parameter -> parameter.getKind() == IrParameterKind.Regular && parameter.getVarargElementType() != null)
                .findFirst().orElse(null);
            if (rest == null) return;
            var elementType = rest.getVarargElementType();
            if (!elementType.equals(IrTypesKt.makeNotNull(elementType))) return;
            if (!isDebugRestValue(elementType) && !isDebugRestCollection(elementType)) return;
            var declaration = site(function.getStartOffset());
            if (declaration == null) return;
            int offset = declaration.offset();
            var call = BuildersKt.IrCallImpl(offset, offset, bindEngineRest.getOwner().getReturnType(),
                bindEngineRest, 0, null, null);
            setFrameIdentityArguments(call, function, declaration);
            call.getArguments().set(3, boxedAccessorValue(receiver, offset));
            call.getArguments().set(4, boxedAccessorValue(rest, offset));
            // Kotlin may copy a spread array at dispatch. Track the parameter in the
            // author's frame so an in-body mutation never leaves the debugger stale.
            block.getStatements().add(0, call);
        }

        private boolean isDebugRestCollection(IrType type) {
            if (!(type instanceof IrSimpleType simple)) return false;
            var name = IrTypesKt.getClassFqName(type);
            if (name == null) return false;
            var arguments = simple.getArguments();
            return switch (name.asString()) {
                case "kotlin.collections.List" -> arguments.size() == 1 &&
                    arguments.get(0) instanceof IrTypeProjection value && isDebugRestValue(value.getType());
                case "kotlin.collections.Map" -> arguments.size() == 2 &&
                    arguments.get(0) instanceof IrTypeProjection key &&
                    key.getType().equals(context.getIrBuiltIns().getStringType()) &&
                    arguments.get(1) instanceof IrTypeProjection value && isDebugRestValue(value.getType());
                default -> false;
            };
        }

        private static boolean isDebugRestValue(IrType type) {
            var name = IrTypesKt.getClassFqName(type);
            if (name == null) return false;
            if (isAccessorMathType(type)) return true;
            return switch (name.asString()) {
                case "kotlin.Long", "kotlin.Double", "kotlin.Boolean", "kotlin.String",
                    "kotlin.Int", "kotlin.Short", "kotlin.Byte", "kotlin.Float",
                    "godot.scripting.StringName", "godot.scripting.NodePath" -> true;
                default -> false;
            };
        }

        private IrSimpleFunction privateMemberOperator(IrFunction function) {
            if (!(function instanceof IrSimpleFunction operator) ||
                operator.getVisibility() != DescriptorVisibilities.PRIVATE ||
                operator.getModality() != Modality.FINAL || operator.getName().isSpecial()) return null;
            boolean infix = isLongInfixMember(operator);
            if (!operator.isOperator() && !infix) return null;
            var parameters = operator.getParameters();
            var name = operator.getName().asString();
            boolean prefix = parameters.size() == 2 && Set.of("unaryMinus", "unaryPlus", "not").contains(name);
            var builtIns = context.getIrBuiltIns();
            boolean valueArithmetic = isScriptValueArithmetic(operator);
            boolean valueCompare = isScriptValueCompare(operator);
            boolean assignment = memberAssignmentOrigin(operator) != null;
            if (!operator.getTypeParameters().isEmpty() &&
                (!(assignment || valueArithmetic) || !opaqueGenericOperand(operator))) return null;
            boolean isolatedOperand = isLongRangeMemberOperator(operator) || assignment || valueArithmetic;
            boolean binary = parameters.size() == 3 && switch (name) {
                case "plus", "minus", "times", "div", "rem", "get" -> true;
                case "compareTo" -> operator.getReturnType().equals(builtIns.getIntType());
                case "contains" -> operator.getReturnType().equals(builtIns.getBooleanType());
                default -> false;
            };
            boolean indexedSet = parameters.size() == 4 && name.equals("set") &&
                operator.getReturnType().equals(builtIns.getUnitType());
            if ((!prefix && !binary && !indexedSet && !isolatedOperand && !infix) ||
                parameters.get(0).getKind() != IrParameterKind.DispatchReceiver ||
                parameters.get(1).getKind() != IrParameterKind.ExtensionReceiver ||
                !isClassOrDerivedFrom(parameters.get(0).getType(), "godot.scripting.GodotScript") ||
                (binary && !valueArithmetic && !isDebuggerScalar(operator.getReturnType()))) return null;
            // The resolved body receives its initialized actual parameters after Kotlin has evaluated
            // the receiver, index and value. Keep that order and skip unproven object payloads.
            for (int index = 2; index < parameters.size(); index++) {
                var argument = parameters.get(index);
                if (argument.getKind() != IrParameterKind.Regular || argument.getName().isSpecial() ||
                    argument.getVarargElementType() != null ||
                    (!valueCompare && !assignment && !valueArithmetic && !isDebuggerScalar(argument.getType()))) return null;
            }
            return operator;
        }

        private boolean isLongInfixMember(IrSimpleFunction function) {
            var parameters = function.getParameters();
            var longType = context.getIrBuiltIns().getLongType();
            return function.isInfix() && parameters.size() == 3 &&
                parameters.get(2).getType().equals(longType) && function.getReturnType().equals(longType);
        }

        private boolean isLongRangeMemberOperator(IrSimpleFunction function) {
            var parameters = function.getParameters();
            var name = function.getName().asString();
            var returned = function.getReturnType();
            return parameters.size() == 3 && (name.equals("rangeTo") || name.equals("rangeUntil")) &&
                parameters.get(2).getType().equals(context.getIrBuiltIns().getLongType()) &&
                returned.equals(IrTypesKt.makeNotNull(returned)) &&
                new FqName("kotlin.ranges.LongRange").equals(IrTypesKt.getClassFqName(returned));
        }

        // Entry, caller mapping and indexed refresh all pass through privateMemberOperator.
        private boolean directMethodOperand(IrSimpleFunction function, IrType type) {
            var parameters = function.getTypeParameters();
            return parameters.size() == 1 && type instanceof IrSimpleType simple &&
                simple.getClassifier() == parameters.get(0).getSymbol();
        }

        private boolean opaqueGenericOperand(IrSimpleFunction function) {
            var type = function.getParameters().get(2).getType();
            if (directMethodOperand(function, type)) return true;
            if (!(type instanceof IrSimpleType operand) ||
                !isScriptValue(IrTypesKt.makeNotNull(type), function, ValueRole.OPERAND)) return false;
            for (var parameter : function.getTypeParameters()) {
                if (operand.getArguments().stream().noneMatch(argument ->
                    argument instanceof IrTypeProjection projection &&
                    projection.getType() instanceof IrSimpleType nested &&
                    nested.getClassifier() == parameter.getSymbol())) return false;
            }
            return true;
        }

        private boolean supportedArithmeticOperand(IrSimpleFunction function, IrType type) {
            return isDebuggerScalar(type) || directMethodOperand(function, type) ||
                isScriptValue(IrTypesKt.makeNotNull(type), function, ValueRole.OPERAND);
        }

        private IrStatementOrigin memberAssignmentOrigin(IrSimpleFunction function) {
            var parameters = function.getParameters();
            var types = context.getIrBuiltIns();
            if (parameters.size() != 3 || !function.getReturnType().equals(types.getUnitType()) ||
                !supportedArithmeticOperand(function, parameters.get(2).getType())) return null;
            var kinds = IrStatementOrigin.Companion;
            return switch (function.getName().asString()) {
                case "plusAssign" -> kinds.getPLUSEQ();
                case "minusAssign" -> kinds.getMINUSEQ();
                case "timesAssign" -> kinds.getMULTEQ();
                case "divAssign" -> kinds.getDIVEQ();
                case "remAssign" -> kinds.getPERCEQ();
                default -> null;
            };
        }

        private record ArithmeticOrigins(IrStatementOrigin direct, IrStatementOrigin update) {}
        private static final Map<String, ArithmeticOrigins> VALUE_ARITHMETIC = Map.of(
            "plus", new ArithmeticOrigins(IrStatementOrigin.Companion.getPLUS(), IrStatementOrigin.Companion.getPLUSEQ()),
            "minus", new ArithmeticOrigins(IrStatementOrigin.Companion.getMINUS(), IrStatementOrigin.Companion.getMINUSEQ()),
            "times", new ArithmeticOrigins(IrStatementOrigin.Companion.getMUL(), IrStatementOrigin.Companion.getMULTEQ()),
            "div", new ArithmeticOrigins(IrStatementOrigin.Companion.getDIV(), IrStatementOrigin.Companion.getDIVEQ()),
            "rem", new ArithmeticOrigins(IrStatementOrigin.Companion.getPERC(), IrStatementOrigin.Companion.getPERCEQ())
        );

        private boolean isScriptValueArithmetic(IrSimpleFunction function) {
            var parameters = function.getParameters();
            if (parameters.size() != 3 || !VALUE_ARITHMETIC.containsKey(function.getName().asString()) ||
                parameters.get(1).getKind() != IrParameterKind.ExtensionReceiver ||
                !supportedArithmeticOperand(function, parameters.get(2).getType())) return false;
            var returned = function.getReturnType();
            // The debugger only snapshots the scalar operand; the result stays in Kotlin.
            return returned.equals(parameters.get(1).getType()) && isScriptValue(returned, function, ValueRole.RESULT);
        }

        private boolean isScriptValueCompare(IrSimpleFunction function) {
            var parameters = function.getParameters();
            return parameters.size() == 3 && function.getName().asString().equals("compareTo") &&
                parameters.get(1).getKind() == IrParameterKind.ExtensionReceiver &&
                function.getReturnType().equals(context.getIrBuiltIns().getIntType()) &&
                parameters.get(2).getType().equals(parameters.get(1).getType()) &&
                isPrivateScriptValue(parameters.get(2).getType(), function);
        }

        private boolean isPrivateScriptValue(IrType type, IrSimpleFunction function) {
            return isScriptValue(type, function, ValueRole.LOCAL);
        }

        private enum ValueRole { LOCAL, RESULT, OPERAND }

        private boolean isScriptValue(IrType type, IrSimpleFunction function, ValueRole role) {
            var value = IrTypesKt.getClass(type);
            var owner = IrUtilsKt.getFileOrNull(function);
            if (value == null || owner == null || !scriptFiles.contains(owner) ||
                !(value.getParent() instanceof IrFile file) || !scriptFiles.contains(file)) return false;
            boolean local = value.getVisibility() == DescriptorVisibilities.PRIVATE && file == owner;
            boolean shared = role != ValueRole.LOCAL && value.getVisibility() == DescriptorVisibilities.INTERNAL;
            return (local || shared) && type.equals(IrTypesKt.makeNotNull(type)) &&
                value.getKind() == ClassKind.CLASS && value.getModality() == Modality.FINAL &&
                !value.isValue() && (role == ValueRole.OPERAND || value.getTypeParameters().isEmpty()) &&
                value.getSuperTypes().equals(List.of(context.getIrBuiltIns().getAnyType()));
        }

        private IrVariable memberOperatorToken(IrSimpleFunction operator, IrBody body) {
            var returnType = operator.getReturnType();
            var name = operator.getName().asString();
            boolean unitSet = name.equals("set") && returnType.equals(context.getIrBuiltIns().getUnitType());
            // Keep the frame local to the inlined body. These operators take no callback,
            // and the IR body proof below preserves local returns and finally.
            boolean scalarInlineOperator = isDebuggerScalar(returnType) && switch (name) {
                case "unaryMinus", "unaryPlus", "not", "plus", "minus", "times", "div", "rem" -> true;
                // privateMemberOperator has already proved the single formal shape.
                case "compareTo", "contains", "get" -> isDebuggerScalar(operator.getParameters().get(2).getType());
                default -> false;
            };
            boolean longRange = isLongRangeMemberOperator(operator);
            boolean memberAssignment = memberAssignmentOrigin(operator) != null;
            boolean privateValueArithmetic = isScriptValueArithmetic(operator);
            // Only proven script value types opt in. The returned or compared
            // Kotlin object is not itself captured in the debugger frame.
            boolean inlineOperator = scalarInlineOperator || longRange || isLongInfixMember(operator) ||
                unitSet || memberAssignment || privateValueArithmetic || isScriptValueCompare(operator);
            if ((operator.isInline() && !inlineOperator) || operator.isSuspend() ||
                (!unitSet && !longRange && !memberAssignment && !privateValueArithmetic &&
                 !isDebuggerScalar(returnType)) ||
                !(body instanceof IrBlockBody block) ||
                !canIsolateStoredBody(operator, block)) return null;
            var declaration = site(operator.getStartOffset());
            var start = site(body.getStartOffset());
            var end = site(body.getEndOffset());
            if (declaration == null || start == null || end == null || end.offset() <= start.offset()) return null;
            int firstHook = splitOperators.statementHookLines().nextSetBit(start.line());
            if (firstHook < 0 || firstHook > end.line()) return null;
            int o = declaration.offset();
            var types = context.getIrBuiltIns();
            var begin = BuildersKt.IrCallImpl(o, o, beginMemberOperator.getOwner().getReturnType(),
                beginMemberOperator, 0, null, null);
            begin.getArguments().set(0, boxedAccessorValue(operator.getParameters().get(0), o));
            begin.getArguments().set(1, IrConstImpl.Companion.string(o, o, types.getStringType(), source));
            begin.getArguments().set(2, IrConstImpl.Companion.string(o, o, types.getStringType(),
                operator.getName().asString()));
            begin.getArguments().set(3, BuildersKt.IrConstImpl(o, o, types.getIntType(), IrConstKind.Int.INSTANCE,
                declaration.line() + 1));
            var formals = new ArrayList<IrVarargElement>();
            var parameters = operator.getParameters();
            for (int index = 2; index < parameters.size(); index++) {
                var argument = parameters.get(index);
                formals.add(IrConstImpl.Companion.string(o, o, types.getStringType(), argument.getName().asString()));
                // A proven script value still stays in Kotlin. Keep the parameter's author
                // name without retaining the object or invoking its getters or toString.
                formals.add(isDebuggerScalar(argument.getType()) ? boxedAccessorValue(argument, o) :
                    memberAssignment || privateValueArithmetic ? scriptArgumentLabel(argument, o) :
                    IrConstImpl.Companion.string(o, o, types.getStringType(), "<not available>"));
            }
            var arrayType = beginMemberOperator.getOwner().getParameters().get(4).getType();
            begin.getArguments().set(4, BuildersKt.IrVarargImpl(o, o, arrayType, types.getAnyNType(), formals));
            return scope.createTemporaryVariable(activeDebugEntry(begin),
                "debugMemberOperatorFrame", false, IrDeclarationOrigin.Companion.getIR_TEMPORARY_VARIABLE(),
                begin.getType(), o, o, false);
        }

        // The runtime verifies the active script receiver and suppresses debugger reads
        // before pushing a new frame. Visibility does not affect either check.
        private boolean scriptAccessorValue(IrType type, IrSimpleFunction accessor) {
            return isScriptValue(IrTypesKt.makeNotNull(type), accessor, ValueRole.OPERAND);
        }

        private AccessorFrame accessorFrame(IrFunction function, IrBody body) {
            if (!(function instanceof IrSimpleFunction accessor) ||
                accessor.getCorrespondingPropertySymbol() == null || !(body instanceof IrBlockBody block) ||
                !canIsolateStoredBody(accessor, block)) return null;
            var property = accessor.getCorrespondingPropertySymbol().getOwner();
            if (property.isDelegated()) return null;
            var extension = accessor.getParameters().stream()
                .filter(it -> it.getKind() == IrParameterKind.ExtensionReceiver).findFirst().orElse(null);
            var receiver = accessor.getParameters().stream()
                .filter(it -> it.getKind() == IrParameterKind.DispatchReceiver).findFirst().orElse(null);
            IrValueParameter valueReceiver = null;
            if (receiver != null) {
                if (extension != null && !isDebuggerScalar(extension.getType())) {
                    if (accessor.isSuspend() ||
                        !(isAccessorMathType(extension.getType()) || isDetachedObjectArgument(extension.getType()) ||
                            isDetachedContainerArgument(extension.getType()) ||
                            isDetachedGodotValueType(extension.getType()) || scriptAccessorValue(extension.getType(), accessor))) return null;
                    // The extension is a debugger local. The dispatch receiver still owns the frame.
                    valueReceiver = extension;
                }
            } else {
                // The runtime accepts a top-level extension only on the same live script object.
                // Inline accessors must also satisfy the authored private value checks below.
                if (!(property.getParent() instanceof IrFile) || extension == null || accessor.isSuspend() ||
                    !isClassOrDerivedFrom(extension.getType(), "godot.scripting.GodotScript")) return null;
                receiver = extension;
            }
            var start = site(body.getStartOffset());
            var end = site(body.getEndOffset());
            if (start == null || end == null || end.line() < start.line()) return null;
            boolean getter = property.getGetter() == accessor;
            var argument = property.getSetter() != accessor ? null : accessor.getParameters().stream()
                .filter(it -> it.getKind() == IrParameterKind.Regular && !it.getName().isSpecial() &&
                    it.getOrigin() == IrDeclarationOrigin.Companion.getDEFINED() &&
                    (isAccessorArgumentType(it.getType()) || scriptAccessorValue(it.getType(), accessor)))
                .findFirst().orElse(null);
            boolean inlineAccessor = accessor.isInline();
            boolean inlineMainThreadOnly = false;
            if (inlineAccessor) {
                var authoredType = getter ? accessor.getReturnType() : argument == null ? null : argument.getType();
                inlineMainThreadOnly = authoredType != null && (isAccessorMathType(authoredType) ||
                    isDetachedObjectArgument(authoredType) || isDetachedContainerArgument(authoredType) ||
                    isDetachedGodotValueType(authoredType));
                var visibility = accessor.getVisibility();
                boolean authoredVisibility = visibility == DescriptorVisibilities.PRIVATE ||
                    accessor.getModality() == Modality.FINAL &&
                    (visibility == DescriptorVisibilities.PUBLIC || visibility == DescriptorVisibilities.INTERNAL ||
                        visibility == DescriptorVisibilities.PROTECTED);
                if (accessor.isSuspend() || !authoredVisibility ||
                    authoredType == null || (!inlineMainThreadOnly && !isDebuggerScalar(authoredType) &&
                        !scriptAccessorValue(authoredType, accessor)) ||
                    (!getter && !accessor.getReturnType().equals(context.getIrBuiltIns().getUnitType()))) return null;
            }
            int firstHook = splitOperators.statementHookLines().nextSetBit(start.line());
            boolean statementBody = firstHook >= 0 && firstHook <= end.line();
            if (!statementBody || (inlineAccessor && !authoredAccessorHeader(accessor, start, getter, false))) {
                start = authoredAccessorOperand(accessor, block, getter);
                if (start == null || end.line() < start.line()) return null;
            }
            String prefix = getter ? "get " : "set ";
            var declaration = getter && extension == null && property.getParent() instanceof IrClass &&
                IrUtilsKt.hasAnnotation(property, new FqName("godot.scripting.Export")) ? site(property.getStartOffset()) : null;
            // Zero deliberately refuses extension getters and properties with no authored source range.
            int exportedGetterStart = declaration == null ? 0 : declaration.line() + 1;
            return new AccessorFrame(receiver, prefix + property.getName().asString(), start, end, argument,
                valueReceiver, valueReceiver != null || inlineMainThreadOnly, exportedGetterStart);
        }

        private static boolean isAccessorMathType(IrType type) {
            var name = IrTypesKt.getClassFqName(type);
            return name != null && ACCESSOR_MATH_TYPES.contains(name);
        }

        private static boolean isDetachedGodotValueType(IrType type) {
            var name = IrTypesKt.getClassFqName(type);
            return name != null && DETACHED_GODOT_VALUE_TYPES.contains(name);
        }

        private boolean isAccessorArgumentType(IrType type) {
            if (isDebuggerScalar(type)) return true;
            var name = IrTypesKt.getClassFqName(type);
            if (name == null) return false;
            if (ACCESSOR_MATH_TYPES.contains(name) || ACCESSOR_ARGUMENT_TYPES.contains(name) ||
                PACKED_ARGUMENT_TYPES.contains(name)) return true;
            if (isAccessorCollectionType(type, name.asString(), 0)) return true;
            // Generated wrapper subclasses carry the same borrowed instance ID as GodotObject.
            return name.parent().asString().equals("godot.api") && isClassOrDerivedFrom(type, "godot.scripting.GodotObject");
        }

        private boolean isClassOrDerivedFrom(IrType type, String baseName) {
            var pending = new ArrayDeque<IrType>();
            var visited = new HashSet<IrClassSymbol>();
            pending.add(type);
            while (!pending.isEmpty()) {
                var next = pending.removeFirst();
                if (!(next instanceof IrSimpleType simple) ||
                    !(simple.getClassifier() instanceof IrClassSymbol symbol) ||
                    !symbol.isBound() || !visited.add(symbol)) continue;
                var owner = IrTypesKt.getClassFqName(next);
                if (owner != null && owner.asString().equals(baseName)) return true;
                pending.addAll(symbol.getOwner().getSuperTypes());
            }
            return false;
        }

        private boolean isAccessorCollectionType(IrType type, String name, int depth) {
            if (depth >= 3 || !(type instanceof IrSimpleType simple)) return false;
            var arguments = simple.getArguments();
            return switch (name) {
                case "kotlin.BooleanArray", "kotlin.ByteArray", "kotlin.CharArray", "kotlin.DoubleArray",
                     "kotlin.FloatArray", "kotlin.IntArray", "kotlin.LongArray", "kotlin.ShortArray",
                     "kotlin.UByteArray", "kotlin.UShortArray", "kotlin.UIntArray", "kotlin.ULongArray" ->
                    arguments.isEmpty();
                case "kotlin.Array" ->
                    arguments.size() == 1 && arguments.get(0) instanceof IrTypeProjection element &&
                    isAccessorCollectionItem(element.getType(), depth + 1, false);
                case "kotlin.collections.List", "kotlin.collections.MutableList" ->
                    arguments.size() == 1 && arguments.get(0) instanceof IrTypeProjection element &&
                    isAccessorCollectionItem(element.getType(), depth + 1, true);
                case "kotlin.collections.Map", "kotlin.collections.MutableMap" ->
                    arguments.size() == 2 && arguments.get(0) instanceof IrTypeProjection key &&
                    key.getType().equals(context.getIrBuiltIns().getStringType()) &&
                    arguments.get(1) instanceof IrTypeProjection value &&
                    isAccessorCollectionItem(value.getType(), depth + 1, true);
                default -> false;
            };
        }

        private boolean isAccessorCollectionItem(IrType type, int depth, boolean allowDynamicLeaf) {
            if (isDebuggerScalar(type) || isAccessorMathType(type) || isDetachedGodotValueType(type)) return true;
            var name = IrTypesKt.getClassFqName(type);
            if (name == null) return false;
            // List and Map keep their dynamic leaf allowance. A tuple only admits
            // captured types proved here, with all nested containers sharing the depth bound.
            return allowDynamicLeaf && name.asString().equals("kotlin.Any") ||
                isAccessorCollectionType(type, name.asString(), depth) || isDetachedValueTuple(type, depth);
        }

        private Site authoredAccessorOperand(IrSimpleFunction accessor, IrBlockBody body, boolean getter) {
            var statements = body.getStatements();
            if (statements.size() != 1) return null;
            var statement = statements.get(0);
            IrExpression value;
            if (statement instanceof IrReturn returned && returned.getReturnTargetSymbol() == accessor.getSymbol()) {
                value = returned.getValue();
            } else if (!getter && statement instanceof IrExpression expression && !(expression instanceof IrReturn)) {
                value = expression;
            } else {
                return null;
            }
            var operand = site(value.getStartOffset());
            if (authoredAccessorHeader(accessor, operand, getter, true)) return operand;
            // A lowered ?. block can start at the selector. Its receiver is
            // evaluated even when null and still has to follow the exact header.
            var receiver = safeCallReceiver(value);
            if (!getter || receiver == value || receiver == null) return null;
            var start = site(receiver.getStartOffset());
            return authoredAccessorHeader(accessor, start, true, true) ? start : null;
        }

        // Match the source header before admitting an expression operand or an inline statement block.
        private boolean authoredAccessorHeader(IrSimpleFunction accessor, Site boundary, boolean getter,
                                               boolean expressionBody) {
            var declaration = site(accessor.getStartOffset());
            if (declaration == null || boundary == null || boundary.offset() <= declaration.offset()) return false;
            var header = new StringBuilder();
            for (int line = declaration.line(); line <= boundary.line(); line++) {
                if (line != declaration.line()) header.append('\n');
                var row = lines.get(line);
                int from = line == declaration.line() ? entry.getColumnNumber(declaration.offset()) : 0;
                int to = line == boundary.line() ? entry.getColumnNumber(boundary.offset()) : row.length();
                if (line == boundary.line() && !expressionBody) {
                    if (to >= row.length() || row.charAt(to) != '{') return false;
                    to++;
                }
                header.append(row, from, to);
            }
            var lexer = new KotlinLexer();
            lexer.start(header.toString());
            var terminator = expressionBody ? KtTokens.EQ : KtTokens.LBRACE;
            var signature = getter ? List.of(KtTokens.LPAR, KtTokens.RPAR, terminator) :
                List.of(KtTokens.LPAR, KtTokens.IDENTIFIER, KtTokens.RPAR, terminator);
            int matched = 0;
            boolean readingResult = false;
            boolean hasResultToken = false;
            boolean inlineModifier = false;
            boolean annotationName = false;
            boolean annotated = false;
            int annotationDepth = 0;
            for (var token = lexer.getTokenType(); token != null; lexer.advance(), token = lexer.getTokenType()) {
                if (KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(token)) continue;
                // The IR range includes annotations on the accessor itself. Consume
                // their balanced argument lists before matching the actual signature.
                if (annotationDepth > 0) {
                    if (token == KtTokens.LPAR) annotationDepth++;
                    if (token == KtTokens.RPAR) annotationDepth--;
                    continue;
                }
                if (annotationName) {
                    if (token != KtTokens.IDENTIFIER) return false;
                    annotationName = false;
                    annotated = true;
                    continue;
                }
                if (matched == 0 && token == KtTokens.AT) {
                    annotationName = true;
                    continue;
                }
                if (matched == 0 && annotated && token == KtTokens.LPAR) {
                    annotationDepth = 1;
                    continue;
                }
                if (matched == 0 && accessor.isInline() && (annotated || lexer.getTokenStart() == 0) &&
                    "inline".equals(lexer.getTokenText())) {
                    inlineModifier = true;
                    continue;
                }
                // The compiler has already validated the result type. Keep the
                // body delimiter strict: a block must not become an expression
                // frame just because its first statement contains an assignment.
                if (getter && matched == 3) {
                    if (!readingResult && token == KtTokens.COLON) {
                        readingResult = true;
                        continue;
                    }
                    if (readingResult && token != terminator) {
                        if (token == KtTokens.LBRACE || token == KtTokens.EQ ||
                            token == KtTokens.RBRACE || token == KtTokens.SEMICOLON) return false;
                        hasResultToken = true;
                        continue;
                    }
                    if (readingResult && !hasResultToken) return false;
                }
                boolean expected = matched == 0
                    ? (annotated || inlineModifier || lexer.getTokenStart() == 0) &&
                        (getter ? "get" : "set").equals(lexer.getTokenText())
                    : (matched <= signature.size() ? token == signature.get(matched - 1) :
                        expressionBody && token == KtTokens.LPAR);
                if (!expected) return false;
                matched++;
            }
            return matched > signature.size();
        }

        private void setAccessorIdentity(IrCall call, AccessorFrame frame, int first) {
            int o = call.getStartOffset();
            var types = context.getIrBuiltIns();
            call.getArguments().set(first, IrConstImpl.Companion.string(o, o, types.getStringType(), source));
            call.getArguments().set(first + 1, IrConstImpl.Companion.string(o, o, types.getStringType(), frame.label()));
            call.getArguments().set(first + 2, BuildersKt.IrConstImpl(o, o, types.getIntType(),
                IrConstKind.Int.INSTANCE, frame.start().line() + 1));
        }

        private IrExpression accessorSnapshot(IrValueParameter parameter, int offset) {
            if (parameter != null && parameter.getParent() instanceof IrSimpleFunction accessor &&
                scriptAccessorValue(parameter.getType(), accessor)) return scriptArgumentLabel(parameter, offset);
            return boxedAccessorValue(parameter, offset);
        }

        private void wrapAccessor(IrBlockBody body, AccessorFrame frame) {
            var types = context.getIrBuiltIns();
            int o = frame.start().offset();
            int end = frame.end().offset();
            var begin = BuildersKt.IrCallImpl(o, o, beginAccessor.getOwner().getReturnType(), beginAccessor, 0, null, null);
            var receiver = BuildersKt.IrGetValueImpl(o, o, frame.receiver().getSymbol(), null);
            begin.getArguments().set(0, BuildersKt.IrTypeOperatorCallImpl(o, o, types.getAnyNType(),
                IrTypeOperator.IMPLICIT_CAST, types.getAnyNType(), receiver));
            setAccessorIdentity(begin, frame, 1);
            var argument = frame.setterArgument();
            var stringType = beginAccessor.getOwner().getParameters().get(4).getType();
            var name = argument == null ? IrConstImpl.Companion.constNull(o, o, stringType) :
                IrConstImpl.Companion.string(o, o, types.getStringType(), argument.getName().asString());
            begin.getArguments().set(4, name);
            begin.getArguments().set(5, accessorSnapshot(argument, o));
            var valueReceiver = frame.valueReceiver();
            begin.getArguments().set(6, BuildersKt.IrConstImpl(o, o, types.getBooleanType(),
                IrConstKind.Boolean.INSTANCE, valueReceiver != null));
            begin.getArguments().set(7, accessorSnapshot(valueReceiver, o));
            begin.getArguments().set(8, BuildersKt.IrConstImpl(o, o, types.getBooleanType(),
                IrConstKind.Boolean.INSTANCE, frame.mainThreadOnly()));
            begin.getArguments().set(9, BuildersKt.IrConstImpl(o, o, types.getIntType(),
                IrConstKind.Int.INSTANCE, frame.exportedGetterStart()));
            var entry = argument != null || valueReceiver != null ? activeDebugEntry(begin) : begin;
            var token = scope.createTemporaryVariable(entry, "godotAccessorFrame", false,
                IrDeclarationOrigin.Companion.getIR_TEMPORARY_VARIABLE(), begin.getType(), o, o, false);
            wrapOwnedBody(body, token, o, end);
        }

        private IrExpression activeDebugEntry(IrCall begin) {
            // Keep boxing and creating debugger snapshots off the inactive path.
            int o = begin.getStartOffset();
            var types = context.getIrBuiltIns();
            var active = BuildersKt.IrCallImpl(o, o, types.getBooleanType(), activeHook, 0, null, null);
            return BuildersKt.IrWhenImpl(o, o, begin.getType(), IrStatementOrigin.Companion.getIF(), List.of(
                BuildersKt.IrBranchImpl(o, o, active, begin),
                BuildersKt.IrElseBranchImpl(o, o, IrConstImpl.Companion.constTrue(o, o, types.getBooleanType()),
                    IrConstImpl.Companion.constNull(o, o, begin.getType()))));
        }

        private void wrapOwnedBody(IrBlockBody body, IrVariable token, int o, int end) {
            var types = context.getIrBuiltIns();
            var finish = BuildersKt.IrCallImpl(o, o, types.getUnitType(), endAuthoredFrame, 0, null, null);
            finish.getArguments().set(0, BuildersKt.IrGetValueImpl(o, o, token.getSymbol(), null));
            var statements = body.getStatements();
            var authored = BuildersKt.IrBlockImpl(o, end, types.getUnitType(), null, List.copyOf(statements));
            var guarded = BuildersKt.IrTryImpl(o, end, types.getUnitType(), authored, List.of(), finish);
            statements.clear();
            statements.add(token);
            statements.add(guarded);
        }

        // Use only the final outer class name, even for star projections. Never pass an
        // authored object to the debug frame, even transiently during stepping.
        private IrExpression scriptArgumentLabel(IrValueParameter parameter, int o) {
            var types = context.getIrBuiltIns();
            var type = parameter.getType();
            if (type instanceof IrSimpleType simple && simple.getClassifier() instanceof IrTypeParameterSymbol) {
                // Snapshot before creating the frame vararg. No erased object survives in the frame.
                var hook = debugHook(context, "snapshotDebugOperatorOperand");
                var snapshot = BuildersKt.IrCallImpl(o, o, types.getAnyNType(), hook, 0, null, null);
                snapshot.getArguments().set(0, boxedAccessorValue(parameter, o));
                return snapshot;
            }
            var name = IrTypesKt.getClass(IrTypesKt.makeNotNull(type)).getName().asString();
            var label = IrConstImpl.Companion.string(o, o, types.getStringType(), "<" + name + ">");
            if (type.equals(IrTypesKt.makeNotNull(type))) return label;
            var absent = BuildersKt.IrCallImpl(o, o, types.getBooleanType(), types.getEqeqeqSymbol(), 0, null, null);
            absent.getArguments().set(0, boxedAccessorValue(parameter, o));
            absent.getArguments().set(1, IrConstImpl.Companion.constNull(o, o, types.getAnyNType()));
            return BuildersKt.IrWhenImpl(o, o, types.getAnyNType(), IrStatementOrigin.Companion.getIF(), List.of(
                BuildersKt.IrBranchImpl(o, o, absent, IrConstImpl.Companion.constNull(o, o, types.getAnyNType())),
                BuildersKt.IrElseBranchImpl(o, o, IrConstImpl.Companion.constTrue(o, o, types.getBooleanType()), label)));
        }

        private IrExpression boxedAccessorValue(IrValueParameter parameter, int offset) {
            var any = context.getIrBuiltIns().getAnyNType();
            if (parameter == null) return IrConstImpl.Companion.constNull(offset, offset, any);
            var value = BuildersKt.IrGetValueImpl(offset, offset, parameter.getSymbol(), null);
            return BuildersKt.IrTypeOperatorCallImpl(offset, offset, any, IrTypeOperator.IMPLICIT_CAST, any, value);
        }

        private static Map<Name, IrVariable> capturedScalars(IrFunction function, Map<Name, IrVariable> candidates) {
            var captures = new LinkedHashMap<Name, IrVariable>();
            if (candidates.isEmpty()) return captures;
            var declared = new HashMap<IrValueSymbol, IrVariable>();
            for (var variable : candidates.values()) declared.put(variable.getSymbol(), variable);
            function.getBody().accept(new IrVisitor<Unit, Void>() {
                @Override public Unit visitElement(IrElement node, Void data) {
                    IrVariable variable = null;
                    if (node instanceof IrGetValue value) variable = declared.get(value.getSymbol());
                    if (node instanceof IrSetValue value) variable = declared.get(value.getSymbol());
                    if (variable != null) captures.put(variable.getName(), variable);
                    node.acceptChildren(this, null);
                    return Unit.INSTANCE;
                }
            }, null);
            return captures;
        }

        private static IrBlock destructuredUnitBody(IrFunction function, IrBlockBody body) {
            var statements = body.getStatements();
            int last = statements.size() - 1;
            if (last < 1) return null;
            var terminal = statements.get(last);
            if (terminal instanceof IrTypeOperatorCall coercion &&
                coercion.getOperator() == IrTypeOperator.IMPLICIT_COERCION_TO_UNIT) {
                terminal = coercion.getArgument();
            } else if (!hasTypeArguments(function.getReturnType(), "kotlin.Unit")) {
                return null;
            }
            if (!(terminal instanceof IrBlock block) || block.getOrigin() != null) return null;
            // FIR groups a destructured Unit callback's authored statements
            // after its parameter declarations, with or without a separate coercion.
            for (int index = 0; index < last; index++) {
                if (!(statements.get(index) instanceof IrVariable variable) ||
                    !isDestructuredLambdaComponent(variable, function)) return null;
            }
            return block;
        }

        private boolean canIsolateStoredBody(IrSimpleFunction function, IrBlockBody body) {
            if (function.getReturnType().equals(context.getIrBuiltIns().getUnitType())) return true;
            var statements = body.getStatements();
            // The Unit-typed try must not swallow a trailing value expression. FIR's explicit
            // return keeps its value and target, and executes the finally on every return path.
            return !statements.isEmpty() && statements.get(statements.size() - 1) instanceof IrReturn returned &&
                returned.getReturnTargetSymbol() == function.getSymbol();
        }

        private boolean isDetachedObjectArgument(IrType type) {
            var name = IrTypesKt.getClassFqName(type);
            if (name == null) return false;
            if (DETACHED_OBJECT_ARGUMENT_TYPES.contains(name)) return true;
            // The debugger only reads the binding's instance ID. Generated wrappers all
            // expose that same slot, including classes outside Node and RefCounted.
            return name.parent().asString().equals("godot.api") &&
                isClassOrDerivedFrom(type, "godot.scripting.GodotObject");
        }

        private record DetachedFormal(IrValueParameter parameter, String debugName) {}
        private record DetachedCallback(Site declaration, List<DetachedFormal> arguments) {}

        private boolean isDetachedContainerArgument(IrType type) {
            var name = IrTypesKt.getClassFqName(type);
            return name != null && (PACKED_ARGUMENT_TYPES.contains(name) ||
                isAccessorCollectionType(type, name.asString(), 0));
        }

        private boolean isDetachedArrayReceiver(IrType type) {
            var name = IrTypesKt.getClassFqName(type);
            return name != null && (PACKED_ARGUMENT_TYPES.contains(name) ||
                (name.parent().asString().equals("kotlin") && name.asString().endsWith("Array") &&
                    isAccessorCollectionType(type, name.asString(), 0)));
        }

        private boolean isDetachedValueTuple(IrType type, int depth) {
            var name = IrTypesKt.getClassFqName(type);
            if (depth >= 3 || name == null || !(type instanceof IrSimpleType tuple)) return false;
            int size = switch (name.asString()) {
                case "kotlin.Pair" -> 2;
                case "kotlin.Triple" -> 3;
                default -> 0;
            };
            return size != 0 && tuple.getArguments().size() == size && tuple.getArguments().stream()
                .allMatch(item -> item instanceof IrTypeProjection projection &&
                    isAccessorCollectionItem(projection.getType(), depth + 1, false));
        }

        private DetachedCallback detachedCallback(IrSimpleFunction function, int firstHook) {
            if (function == null) return null;
            var formals = new ArrayList<DetachedFormal>(function.getParameters().size());
            var arguments = new ArrayList<IrValueParameter>();
            for (var argument : function.getParameters()) {
                var type = argument.getType();
                if (argument.getKind() == IrParameterKind.ExtensionReceiver) {
                    if (!formals.isEmpty() || !(isDetachedObjectArgument(type) || isAccessorMathType(type) ||
                        isDetachedArrayReceiver(type) || isDetachedGodotValueType(type))) return null;
                    // The function's compiler-owned extension receiver is the Kotlin
                    // this. It must not replace the engine invocation's instance.
                    formals.add(new DetachedFormal(argument, "this"));
                } else if (argument.getKind() == IrParameterKind.Regular &&
                    (isDebuggerScalar(type) || isDetachedObjectArgument(type) || isAccessorMathType(type) ||
                        isDetachedGodotValueType(type) ||
                        isDetachedContainerArgument(type) || isDetachedValueTuple(type, 0))) {
                    arguments.add(argument);
                } else {
                    return null;
                }
            }
            var declaration = site(function.getStartOffset());
            if (declaration == null || firstHook <= declaration.line()) return null;
            var authored = authoredLambdaSignature(declaration);
            if (authored != null) return authoredCallback(declaration, firstHook, authored, arguments, formals);

            // Prove the written names and order before the first body hook. Parse only
            // the bounded formal header, never a declaration hidden in the callback body.
            int lineCount = Math.min(16, firstHook - declaration.line());
            var header = new StringBuilder();
            int column = entry.getColumnNumber(declaration.offset());
            for (int index = 0; index < lineCount; index++) {
                var line = lines.get(declaration.line() + index);
                int begin = index == 0 ? column : 0;
                if (header.length() + line.length() - begin > 4096) return null;
                header.append(line, begin, line.length()).append('\n');
            }
            var lexer = new KotlinLexer();
            lexer.start(header);
            if (!consumeCallbackToken(lexer, KtTokens.LBRACE)) return null;
            // With zero IR parameters no authored value needs a source slot. Both the
            // explicit arrow and the bare body syntax describe the same callback.
            if (arguments.isEmpty()) return new DetachedCallback(declaration, formals);
            // The source range from the opening brace to the first body hook is
            // empty apart from trivia. K2 supplies the sole implicit value as it.
            if (arguments.size() == 1 && callbackToken(lexer) == null) {
                var value = arguments.get(0);
                if (!value.getName().asString().equals("it")) return null;
                formals.add(new DetachedFormal(value, "it"));
                return new DetachedCallback(declaration, formals);
            }
            for (int index = 0; index < arguments.size(); index++) {
                var argument = arguments.get(index);
                String name;
                if (argument.getName().isSpecial()) {
                    name = callbackTupleBindings(lexer, argument.getType());
                    if (name == null) return null;
                } else {
                    if (callbackToken(lexer) != KtTokens.IDENTIFIER ||
                        !argument.getName().asString().equals(lexer.getTokenText())) return null;
                    name = lexer.getTokenText();
                    lexer.advance();
                }
                formals.add(new DetachedFormal(argument, name));
                if (consumeCallbackToken(lexer, KtTokens.COLON) && !callbackNominalType(lexer, 0)) return null;
                if (index + 1 < arguments.size() && !consumeCallbackToken(lexer, KtTokens.COMMA)) return null;
            }
            consumeCallbackToken(lexer, KtTokens.COMMA);
            return consumeCallbackToken(lexer, KtTokens.ARROW) ? new DetachedCallback(declaration, formals) : null;
        }

        private SourceLambdaSignature authoredLambdaSignature(Site declaration) {
            return sourceLambdaSignatures.get(new SourcePosition(declaration.line(),
                entry.getColumnNumber(declaration.offset())));
        }

        private DetachedCallback authoredCallback(Site declaration, int firstHook, SourceLambdaSignature authored,
                                                   List<IrValueParameter> arguments, List<DetachedFormal> formals) {
            if (authored.arrowLine() < 0) {
                if (arguments.size() == 1 && arguments.get(0).getName().asString().equals("it")) {
                    formals.add(new DetachedFormal(arguments.get(0), "it"));
                } else if (!arguments.isEmpty()) {
                    return null;
                }
                return new DetachedCallback(declaration, formals);
            }
            if (authored.arrowLine() >= firstHook || arguments.size() != authored.parameters().size()) return null;
            for (int i = 0; i < arguments.size(); i++) {
                var parameter = authored.parameters().get(i);
                var value = arguments.get(i);
                if (parameter.destructured()) {
                    int slots = capturableTupleSlots(value.getType());
                    if (!value.getName().isSpecial() || parameter.names().size() > slots) return null;
                    formals.add(new DetachedFormal(value, "\0" + String.join("\0", parameter.names())));
                } else {
                    var name = parameter.names().get(0);
                    if (!value.getName().asString().equals(name)) return null;
                    formals.add(new DetachedFormal(value, name));
                }
            }
            return new DetachedCallback(declaration, formals);
        }

        private int capturableTupleSlots(IrType type) {
            if (!(type instanceof IrSimpleType simple) || simple.getNullability() == SimpleTypeNullability.MARKED_NULLABLE ||
                !isDetachedValueTuple(type, 0)) return 0;
            return simple.getArguments().size();
        }

        private String callbackTupleBindings(KotlinLexer lexer, IrType type) {
            int slots = capturableTupleSlots(type);
            if (slots == 0 || !consumeCallbackToken(lexer, KtTokens.LPAR)) return null;
            var names = new ArrayList<String>(slots);
            do {
                if (callbackToken(lexer) != KtTokens.IDENTIFIER || names.size() == slots) return null;
                var name = lexer.getTokenText();
                if (name.startsWith("`")) return null;
                names.add(name);
                lexer.advance();
            } while (consumeCallbackToken(lexer, KtTokens.COMMA) && callbackToken(lexer) != KtTokens.RPAR);
            // A debugger variable name cannot contain NUL. The leading separator
            // labels this compiler-only record as the names of a final tuple's slots.
            return consumeCallbackToken(lexer, KtTokens.RPAR) ? "\0" + String.join("\0", names) : null;
        }

        private static boolean callbackNominalType(KotlinLexer lexer, int depth) {
            if (depth > 4) return false;
            do {
                if (!consumeCallbackToken(lexer, KtTokens.IDENTIFIER)) return false;
                if (consumeCallbackToken(lexer, KtTokens.LT)) {
                    do {
                        if (!callbackNominalType(lexer, depth + 1)) return false;
                    } while (consumeCallbackToken(lexer, KtTokens.COMMA) && callbackToken(lexer) != KtTokens.GT);
                    if (!consumeCallbackToken(lexer, KtTokens.GT)) return false;
                }
            } while (consumeCallbackToken(lexer, KtTokens.DOT));
            consumeCallbackToken(lexer, KtTokens.QUEST);
            return true;
        }

        private static boolean consumeCallbackToken(KotlinLexer lexer, IElementType expected) {
            if (callbackToken(lexer) != expected) return false;
            lexer.advance();
            return true;
        }

        private static IElementType callbackToken(KotlinLexer lexer) {
            var token = lexer.getTokenType();
            while (token != null && KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(token)) {
                lexer.advance();
                token = lexer.getTokenType();
            }
            return token;
        }

        private void isolateStatementSnapshot(IrBlockBody body, IrFunction ownerFunction, IrSimpleFunction storedCallback) {
            var start = site(body.getStartOffset());
            var end = site(body.getEndOffset());
            var owner = site(ownerFunction.getStartOffset());
            if (start == null || end == null || owner == null || end.line() < start.line() ||
                body.getStatements().isEmpty()) return;
            // The source statement hooks store their snapshot on the caller's frame.
            // IR-only continuation hooks already restore it after each stop.
            int firstHook = splitOperators.statementHookLines().nextSetBit(start.line());
            if (firstHook < 0 || firstHook > end.line()) return;

            var types = context.getIrBuiltIns();
            int offset = start.offset();
            int callbackHook = firstHook;
            if (storedCallback != null) {
                var declaration = site(storedCallback.getStartOffset());
                if (declaration != null && firstHook <= declaration.line() && authoredLambdaSignature(declaration) != null) {
                    // This line can carry the owner's hook before the lambda's brace.
                    // The authored declaration proves which following lines can belong to the callback.
                    int following = splitOperators.statementHookLines().nextSetBit(declaration.line() + 1);
                    if (following >= 0 && following <= end.line()) callbackHook = following;
                }
            }
            var detached = detachedCallback(storedCallback, callbackHook);
            var scopeHook = storedCallback == null ? saveScope : detached == null ? saveStoredScope : beginStoredCallback;
            var save = BuildersKt.IrCallImpl(offset, offset, scopeHook.getOwner().getReturnType(),
                scopeHook, 0, null, null);
            if (storedCallback != null) {
                var identity = storedCallbackOwners.computeIfAbsent(ownerFunction, ignored -> {
                    int begin = owner.offset();
                    var capture = BuildersKt.IrCallImpl(begin, begin, captureFrame.getOwner().getReturnType(),
                        captureFrame, 0, null, null);
                    setFrameIdentityArguments(capture, ownerFunction, owner);
                    return new Scope(ownerFunction.getSymbol()).createTemporaryVariable(capture, "godotFrameToken", false,
                        IrDeclarationOrigin.Companion.getIR_TEMPORARY_VARIABLE(), capture.getType(), begin, begin, false);
                });
                save.getArguments().set(0, BuildersKt.IrGetValueImpl(offset, offset, identity.getSymbol(), null));
                if (detached != null) {
                    save.getArguments().set(1, IrConstImpl.Companion.string(offset, offset, types.getStringType(), source));
                    save.getArguments().set(2, IrConstImpl.Companion.string(offset, offset, types.getStringType(),
                        "lambda in " + ownerFunction.getName().asString()));
                    save.getArguments().set(3, BuildersKt.IrConstImpl(offset, offset, types.getIntType(),
                        IrConstKind.Int.INSTANCE, detached.declaration().line() + 1));
                    boolean hasObjectArguments = detached.arguments().stream().anyMatch(
                        argument -> isDetachedObjectArgument(argument.parameter().getType()));
                    save.getArguments().set(4, BuildersKt.IrConstImpl(offset, offset, types.getBooleanType(),
                        IrConstKind.Boolean.INSTANCE, hasObjectArguments));
                    var fields = new ArrayList<IrVarargElement>();
                    for (var argument : detached.arguments()) {
                        fields.add(IrConstImpl.Companion.string(offset, offset, types.getStringType(),
                            argument.debugName()));
                        fields.add(BuildersKt.IrTypeOperatorCallImpl(offset, offset, types.getAnyNType(),
                            IrTypeOperator.IMPLICIT_CAST, types.getAnyNType(),
                            BuildersKt.IrGetValueImpl(offset, offset, argument.parameter().getSymbol(), null)));
                    }
                    var arrayType = beginStoredCallback.getOwner().getParameters().get(5).getType();
                    save.getArguments().set(5,
                        BuildersKt.IrVarargImpl(offset, offset, arrayType, types.getAnyNType(), fields));
                }
            } else {
                setFrameIdentityArguments(save, ownerFunction, owner);
            }
            IrExpression entry = save;
            if (detached != null) {
                // Avoid boxing the formals or making their array with the debugger disabled.
                var active = BuildersKt.IrCallImpl(offset, offset, types.getBooleanType(), activeHook, 0, null, null);
                entry = BuildersKt.IrWhenImpl(offset, offset, save.getType(), IrStatementOrigin.Companion.getIF(), List.of(
                    BuildersKt.IrBranchImpl(offset, offset, active, save),
                    BuildersKt.IrElseBranchImpl(offset, offset, IrConstImpl.Companion.constTrue(offset, offset, types.getBooleanType()),
                        IrConstImpl.Companion.constNull(offset, offset, save.getType()))));
            }
            var saved = scope.createTemporaryVariable(entry, "debugScope", false,
                IrDeclarationOrigin.Companion.getIR_TEMPORARY_VARIABLE(), save.getType(), offset, offset, false);

            var restore = BuildersKt.IrCallImpl(offset, offset, types.getUnitType(), restoreScope, 0, null, null);
            restore.getArguments().set(0, BuildersKt.IrGetValueImpl(offset, offset, saved.getSymbol(), null));

            var statements = body.getStatements();
            var authored = BuildersKt.IrBlockImpl(offset, end.offset(), types.getUnitType(), null, List.copyOf(statements));
            // A stored callback carries the owner invocation's identity, never the frame.
            // On an unrelated invocation, temporarily refuse to report its lines as the active method.
            // Restoring in finally also covers exceptions and non-local returns.
            var isolated = BuildersKt.IrTryImpl(offset, end.offset(), types.getUnitType(), authored, List.of(), restore);
            statements.clear();
            statements.add(saved);
            statements.add(isolated);
        }

        private void setFrameIdentityArguments(IrCall call, IrFunction ownerFunction, Site owner) {
            if (accessorHookFrame != null && ownerFunction == frameFunction) {
                setAccessorIdentity(call, accessorHookFrame, 0);
                return;
            }
            int offset = call.getStartOffset();
            var types = context.getIrBuiltIns();
            call.getArguments().set(0, IrConstImpl.Companion.string(offset, offset, types.getStringType(), source));
            call.getArguments().set(1, IrConstImpl.Companion.string(offset, offset, types.getStringType(),
                ownerFunction.getName().asString()));
            call.getArguments().set(2, BuildersKt.IrConstImpl(offset, offset, types.getIntType(),
                IrConstKind.Int.INSTANCE, owner.line() + 1));
        }

        private void transformScopedStatements(List<IrStatement> statements, boolean captureInitializedVals) {
            transformScopedStatements(statements, captureInitializedVals, null);
        }

        private void transformScopedStatements(List<IrStatement> statements, boolean captureInitializedVals, IrFunction collectionBody) {
            transformScopedStatements(statements, captureInitializedVals, collectionBody, null);
        }

        private void transformScopedStatements(List<IrStatement> statements, boolean captureInitializedVals,
                                               IrFunction collectionBody, IrBlock boundWhen) {
            var enclosingComponents = collectionComponents;
            // A proven immediate lambda owns its destructured formals even when
            // its result does not use the separate collection-result hook.
            IrFunction parameterBody = collectionBody;
            if (parameterBody == null && scope != null &&
                scope.getScopeOwnerSymbol().getOwner() instanceof IrFunction callback && inlineFrameBodies.contains(callback)) {
                parameterBody = callback;
            }
            boolean namedLocalScope = namedLocalBody != null && scope != null &&
                scope.getScopeOwnerSymbol().getOwner() == namedLocalBody;
            boolean collectionScope = namedLocalScope || parameterBody != null || !enclosingComponents.isEmpty();
            // Proven immediate callbacks share the caller's debug frame, so a
            // continuation can precede any snapshot of their initialized vals.
            boolean captureCallbackValues = scope != null &&
                scope.getScopeOwnerSymbol().getOwner() instanceof IrFunction owner &&
                (owner == namedLocalBody || inlineFrameBodies.contains(owner) || scopedResultBodies.contains(owner));
            Map<Name, IrValueDeclaration> components = collectionScope
                ? new LinkedHashMap<>(enclosingComponents) : Map.of();
            collectionComponents = components;
            var enclosingHiddenBindings = hiddenInlineBindings;
            var enclosingCatchBindings = catchBindings;
            var enclosingWhenSubjects = authoredWhenSubjects;
            if (!catchBindings.isEmpty()) catchBindings = new LinkedHashMap<>(catchBindings);
            try {
                if (collectionBody != null) {
                    for (var parameter : collectionBody.getParameters()) {
                        // The exact boxed scalar can be read, including an actual null.
                        if (parameter.getKind() == IrParameterKind.Regular && !parameter.getName().isSpecial() &&
                            isDebuggerScalar(parameter.getType())) {
                            components.put(parameter.getName(), parameter);
                        }
                    }
                }
                var initialized = new LinkedHashMap<>(liveScalars);
                liveScalars = initialized;
                var uninitialized = new ArrayList<IrVariable>();
                for (int index = 0; index < statements.size(); index++) {
                    var statement = statements.get(index);
                    if (collectionBody != null && index == statements.size() - 1 && statement instanceof IrReturn result &&
                        result.getReturnTargetSymbol() == collectionBody.getSymbol()) {
                        var enclosingResult = scopedCallbackBlock;
                        // K2 can put the source statement sequence and its implicit result
                        // in one origin-less block starting at the first authored statement.
                        var owner = site(result.getStartOffset());
                        if (result.getValue() instanceof IrBlock block && block.getOrigin() == null &&
                            (owner == null || !lines.get(owner.line()).startsWith("return", entry.getColumnNumber(owner.offset())))) {
                            scopedCallbackBlock = block;
                        }
                        try {
                            statements.set(index, (IrStatement) result.transform(this, null));
                        } finally {
                            scopedCallbackBlock = enclosingResult;
                        }
                        instrumentScopedCallbackResult(result, collectionBody, components);
                    } else {
                        statements.set(index, (IrStatement) statement.transform(this, null));
                    }
                    // An initializer still sees the preceding scope. Afterward even a declaration
                    // we cannot refresh must hide an earlier scalar with the same source name.
                    if (statement instanceof IrVariable variable) {
                        if (boundWhen != null && index == 0) {
                            instrumentWhenSubject(boundWhen, variable);
                            // The outer statement hook runs before the subject is initialized.
                            // Its resolved binding first becomes visible inside this choice.
                            authoredWhenSubjects = new HashSet<>(enclosingWhenSubjects);
                            authoredWhenSubjects.add(variable.getSymbol());
                        }
                        if (collectionScope) {
                            var shadowed = components.remove(variable.getName());
                            boolean destructured = parameterBody != null &&
                                isDestructuredLambdaComponent(variable, parameterBody);
                            boolean boundComponent = destructured &&
                                (collectionBody != null || isDebuggerScalar(variable.getType()));
                            // A first-line declaration can shadow the caller's last snapshot
                            // before the source scanner runs or before its first assignment.
                            boolean unreadableLocal = variable.getOrigin() == IrDeclarationOrigin.Companion.getDEFINED() &&
                                !variable.getName().isSpecial() &&
                                (variable.getInitializer() == null || !isDebuggerScalar(variable.getType()));
                            if (destructured && !boundComponent || unreadableLocal)
                                hideInlineBinding(variable.getName());
                            if (boundComponent || (namedLocalScope || shadowed != null) &&
                                refreshableScalar(variable, true) && variable.getInitializer() != null) {
                                components.put(variable.getName(), variable);
                            }
                        }
                        initialized.remove(variable.getName());
                        boolean shadowsCatch = catchBindings.containsKey(variable.getName());
                        if (shadowsCatch) catchBindings.put(variable.getName(), null);
                        if (refreshableScalar(variable, captureInitializedVals || shadowsCatch || captureCallbackValues)) {
                            if (variable.getInitializer() == null) uninitialized.add(variable);
                            else initialized.put(variable.getName(), variable);
                        }
                    } else if (statement instanceof IrLocalDelegatedProperty property) {
                        if (collectionScope) {
                            components.remove(property.getName());
                            if (!property.getName().isSpecial()) hideInlineBinding(property.getName());
                        }
                        initialized.remove(property.getName());
                        if (catchBindings.containsKey(property.getName())) catchBindings.put(property.getName(), null);
                    } else if (!uninitialized.isEmpty()) {
                        // Track only writes which dominate the following statements in this scope.
                        // The RHS itself is transformed before the write makes the local readable.
                        uninitialized.removeIf(variable -> {
                            if (!assignsOnFallthrough(statement, variable)) return false;
                            initialized.put(variable.getName(), variable);
                            return true;
                        });
                    }
                }
                if (boundWhen != null) instrumentWhenLabels(boundWhen, (IrVariable) statements.get(0));
            } finally {
                authoredWhenSubjects = enclosingWhenSubjects;
                catchBindings = enclosingCatchBindings;
                collectionComponents = enclosingComponents;
                hiddenInlineBindings = enclosingHiddenBindings;
            }
        }

        private void hideInlineBinding(Name name) {
            var hidden = new LinkedHashSet<>(hiddenInlineBindings);
            hidden.add(name);
            hiddenInlineBindings = hidden;
        }

        private static boolean isDestructuredLambdaComponent(IrVariable variable, IrFunction lambda) {
            if (variable.getName().isSpecial() || variable.getOrigin() != IrDeclarationOrigin.Companion.getIR_DESTRUCTURED_PARAMETER_VARIABLE() ||
                !(variable.getInitializer() instanceof IrCall component) ||
                !(component.getOrigin() instanceof IrStatementOrigin.COMPONENT_N) || component.getArguments().size() != 1 ||
                !(component.getArguments().get(0) instanceof IrGetValue receiver)) return false;
            return lambda.getParameters().stream().anyMatch(parameter -> parameter.getSymbol() == receiver.getSymbol());
        }

        /** A separate source line for the synchronous callback's direct, implicit result. */
        private void instrumentScopedCallbackResult(IrReturn result, IrFunction lambda, Map<Name, IrValueDeclaration> components) {
            var start = site(lambda.getStartOffset());
            var original = result.getValue();
            // K2 groups a multiline implicit result with the preceding source statements.
            // The hook belongs to its final expression, after those statements finish.
            IrBlock statements = original instanceof IrBlock block && block.getOrigin() == null ? block : null;
            int last = statements == null ? -1 : statements.getStatements().size() - 1;
            if (statements != null && (last < 0 || !(statements.getStatements().get(last) instanceof IrExpression))) return;
            var value = statements == null ? original : (IrExpression) statements.getStatements().get(last);
            var location = expressionSite(value);
            if (location == null && value instanceof IrWhen guard && shortCircuitOperand(guard) != null) {
                // Keep the entire authored short-circuit expression behind a single stop.
                var first = site(guard.getBranches().get(0).getCondition().getStartOffset());
                if (first != null && !splitOperators.statementHookLines().get(first.line())) {
                    location = first;
                }
            }
            if (start == null || location == null || location.line() <= start.line() ||
                !location.prefix().chars().allMatch(ch -> ch == '(' || Character.isWhitespace(ch))) return;
            int leading = splitOperators.leadingTokens().getOrDefault(location.line(), -1);
            if (leading < 0) return;
            var authored = site(location.offset() - entry.getColumnNumber(location.offset()) + leading);
            if (authored == null) return;
            if (statements != null && statements.getStatements().subList(0, last).stream().anyMatch(statement ->
                statement instanceof IrVariable variable && (components.containsKey(variable.getName()) ||
                    liveScalars.containsKey(variable.getName())) ||
                statement instanceof IrLocalDelegatedProperty property && (components.containsKey(property.getName()) ||
                    liveScalars.containsKey(property.getName())))) return;
            var instrumented = BuildersKt.IrBlockImpl(authored.offset(), value.getEndOffset(), value.getType(), null,
                List.of(continuationCall(authored, components), value));
            if (statements == null) result.setValue(instrumented);
            else statements.getStatements().set(last, instrumented);
        }

        private enum AssignmentFlow {
            UNPROVEN, ASSIGNED, EXITS;

            AssignmentFlow join(AssignmentFlow other) {
                if (this == EXITS) return other;
                if (other == EXITS) return this;
                return this == other ? this : UNPROVEN;
            }
        }

        private boolean assignsOnFallthrough(IrStatement statement, IrVariable variable) {
            return assignmentFlow(statement, variable) == AssignmentFlow.ASSIGNED;
        }

        private AssignmentFlow assignmentFlow(IrStatement statement, IrVariable variable) {
            if (statement instanceof IrSetValue write && write.getSymbol() == variable.getSymbol())
                return AssignmentFlow.ASSIGNED;
            if (statement instanceof IrThrow ||
                statement instanceof IrReturn returned && returned.getReturnTargetSymbol() == scope.getScopeOwnerSymbol())
                return AssignmentFlow.EXITS;
            // A resolved non-null Nothing call has no normal return edge, even
            // when it does the throwing inside an authored helper. Nothing? can
            // still return null. Leave jumps and other Nothing expressions to
            // their own control-flow rules.
            if (statement instanceof IrCall call && call.getType().equals(context.getIrBuiltIns().getNothingType()))
                return AssignmentFlow.EXITS;
            if (statement instanceof IrTypeOperatorCall coercion &&
                coercion.getOperator() == IrTypeOperator.IMPLICIT_COERCION_TO_UNIT)
                return assignmentFlow(coercion.getArgument(), variable);
            if (statement instanceof IrLoop loop) return loopAssignmentFlow(loop, variable);
            if (statement instanceof IrBlock block && !(block instanceof IrReturnableBlock)) {
                var statements = block.getStatements();
                if (block.getOrigin() == null && statements.size() == 1 &&
                    statements.get(0) instanceof IrLoop loop) return loopAssignmentFlow(loop, variable);

                // A subject-based when evaluates a temporary before selecting one of its arms.
                if (block.getOrigin() == IrStatementOrigin.Companion.getWHEN() && statements.size() == 2 &&
                    statements.get(0) instanceof IrVariable subject && !subject.isVar() &&
                    statements.get(1) instanceof IrWhen choice && choice.getOrigin() == block.getOrigin())
                    return assignmentFlow(choice, variable);
                if (sourceBlock(block)) {
                    var result = AssignmentFlow.UNPROVEN;
                    for (var child : statements) {
                        var flow = assignmentFlow(child, variable);
                        if (flow == AssignmentFlow.EXITS) return flow;
                        if (flow == AssignmentFlow.ASSIGNED) result = flow;
                    }
                    return result;
                }
            }
            if (statement instanceof IrWhen choice && (choice.getOrigin() == IrStatementOrigin.Companion.getIF() ||
                choice.getOrigin() == IrStatementOrigin.Companion.getWHEN())) {
                var branches = choice.getBranches();
                if (branches.isEmpty() || !(branches.get(branches.size() - 1) instanceof IrElseBranch))
                    return AssignmentFlow.UNPROVEN;
                var result = AssignmentFlow.EXITS;
                for (var branch : branches) result = result.join(assignmentFlow(branch.getResult(), variable));
                return result;
            }
            if (statement instanceof IrTry attempted) {
                // Exceptions may enter any catch before the try body's assignment.
                var result = assignmentFlow(attempted.getTryResult(), variable);
                for (var caught : attempted.getCatches()) result = result.join(assignmentFlow(caught.getResult(), variable));
                var cleanup = attempted.getFinallyExpression();
                if (cleanup == null || result == AssignmentFlow.EXITS) return result;
                // The finally block can prove assignment on a normally completing
                // edge, but cannot make an escaping try/catch reach the next statement.
                var cleanupFlow = assignmentFlow(cleanup, variable);
                return cleanupFlow == AssignmentFlow.UNPROVEN ? result : cleanupFlow;
            }
            return AssignmentFlow.UNPROVEN;
        }

        private AssignmentFlow loopAssignmentFlow(IrLoop loop, IrVariable variable) {
            List<IrStatement> statements;
            IrLoop restartOnly = null;
            if (loop instanceof IrDoWhileLoop && loop.getOrigin() == IrStatementOrigin.Companion.getDO_WHILE_LOOP() &&
                loop.getBody() instanceof IrComposite body) {
                statements = body.getStatements();
            } else if (loop instanceof IrWhileLoop && loop.getOrigin() == IrStatementOrigin.Companion.getWHILE_LOOP() &&
                       loop.getCondition() instanceof IrConst condition && Boolean.TRUE.equals(condition.getValue()) &&
                       loop.getBody() instanceof IrBlock body && sourceBlock(body)) {
                statements = body.getStatements();
                restartOnly = loop;
            } else {
                return AssignmentFlow.UNPROVEN;
            }

            // Both loops execute their body at least once. A same-loop continue
            // in while (true) only restarts: it cannot reach the post-loop hook.
            for (var statement : statements) {
                if (mayTransferBeforeWrite(statement, variable, restartOnly)) return AssignmentFlow.UNPROVEN;
                var flow = assignmentFlow(statement, variable);
                if (flow != AssignmentFlow.UNPROVEN) return flow;
            }
            return AssignmentFlow.UNPROVEN;
        }

        private boolean mayTransferBeforeWrite(IrStatement statement, IrVariable variable, IrLoop restartOnly) {
            if (statement instanceof IrTypeOperatorCall coercion &&
                coercion.getOperator() == IrTypeOperator.IMPLICIT_COERCION_TO_UNIT)
                return mayTransferBeforeWrite(coercion.getArgument(), variable, restartOnly);
            if (statement instanceof IrBlock block && sourceBlock(block)) {
                for (var child : block.getStatements()) {
                    if (mayTransferBeforeWrite(child, variable, restartOnly)) return true;
                    if (assignmentFlow(child, variable) != AssignmentFlow.UNPROVEN) return false;
                }
                return false;
            }
            if (statement instanceof IrWhen choice && (choice.getOrigin() == IrStatementOrigin.Companion.getIF() ||
                choice.getOrigin() == IrStatementOrigin.Companion.getWHEN())) {
                // Guards run before the selected body. Do not assume that a
                // write in the body protects a transfer in a guard.
                return choice.getBranches().stream().anyMatch(branch ->
                    hasOutwardLoopTransfer(branch.getCondition(), restartOnly) ||
                    mayTransferBeforeWrite(branch.getResult(), variable, restartOnly));
            }
            if (statement instanceof IrTry attempted) {
                var cleanup = attempted.getFinallyExpression();
                // Both try and catch transfers execute cleanup. A proven
                // cleanup write also covers a delayed break or continue.
                if (cleanup != null && assignmentFlow(cleanup, variable) == AssignmentFlow.ASSIGNED &&
                    !mayTransferBeforeWrite(cleanup, variable, restartOnly)) return false;
            }
            return hasOutwardLoopTransfer(statement, restartOnly);
        }

        private static boolean hasOutwardLoopTransfer(IrStatement statement, IrLoop restartOnly) {
            class LoopTransferSearch extends IrVisitor<Unit, Void> {
                final Set<IrLoop> nestedLoops = new HashSet<>();
                boolean found;

                @Override public Unit visitElement(IrElement node, Void unused) {
                    if (found) return Unit.INSTANCE;
                    if (node instanceof IrBreakContinue jump) {
                        // A transfer handled wholly inside a nested loop cannot
                        // skip a later write in this loop's body.
                        found = !(jump instanceof IrContinue && jump.getLoop() == restartOnly) &&
                            !nestedLoops.contains(jump.getLoop());
                    } else if (node instanceof IrLoop nested) {
                        nestedLoops.add(nested);
                        node.acceptChildren(this, null);
                        nestedLoops.remove(nested);
                    } else {
                        node.acceptChildren(this, null);
                    }
                    return Unit.INSTANCE;
                }
            }

            var search = new LoopTransferSearch();
            statement.accept(search, null);
            return search.found;
        }

        // Mutable or late-assigned scalar locals can be read once definitely assigned.
        private boolean refreshableScalar(IrVariable variable, boolean captureInitializedVals) {
            if ((!captureInitializedVals && !variable.isVar() && variable.getInitializer() != null) ||
                variable.getName().isSpecial() ||
                variable.getOrigin() != IrDeclarationOrigin.Companion.getDEFINED()) return false;
            return isDebuggerScalar(variable.getType());
        }

        private boolean isDebuggerScalar(IrType original) {
            var types = context.getIrBuiltIns();
            var type = IrTypesKt.makeNotNull(original);
            return type.equals(types.getLongType()) || type.equals(types.getIntType()) ||
                type.equals(types.getDoubleType()) || type.equals(types.getBooleanType()) ||
                type.equals(types.getFloatType()) || type.equals(types.getStringType()) ||
                type.equals(types.getCharType()) || type.equals(types.getByteType()) ||
                type.equals(types.getShortType());
        }

        // Kotlin/Native lowers Worker.execute's job to an unbound function.
        // The producer may capture, but a job must never inherit the caller's
        // frame token or references added by the source-level snapshot pass.
        private void filterWorkerSnapshot(IrCall call) {
            if (!isNamedCall(call, "godot.binding.ScriptBreaks.line", 4)) return;
            var location = site(call.getStartOffset());
            var args = call.getArguments();
            if (location == null || !splitOperators.statementHookLines().get(location.line()) ||
                !(args.get(1) instanceof IrConst line) || !Integer.valueOf(location.line() + 1).equals(line.getValue()) ||
                !(args.get(2) instanceof IrConst path) || !source.equals(path.getValue()) ||
                !(args.get(3) instanceof IrCall array) || !isNamedCall(array, "kotlin.arrayOf", 1) ||
                !(array.getArguments().get(0) instanceof IrVararg entries)) return;
            var elements = entries.getElements();
            if (elements.size() % 2 != 0) return;
            var retained = new ArrayList<IrVarargElement>();
            for (int i = 0; i < elements.size(); i += 2) {
                if (!(elements.get(i) instanceof IrConst key) || !(key.getValue() instanceof String) ||
                    !(elements.get(i + 1) instanceof IrExpression value)) return;
                if (primitiveEqualityOperand(value) instanceof IrGetValue read) {
                    IrDeclaration owner = read.getSymbol().getOwner();
                    while (owner != workerJob && owner.getParent() instanceof IrDeclaration parent) owner = parent;
                    if (owner != workerJob) continue;
                } else if (!(value instanceof IrConst)) return;
                retained.add(key);
                retained.add(value);
            }
            if (retained.size() != elements.size()) {
                array.getArguments().set(0, BuildersKt.IrVarargImpl(entries.getStartOffset(), entries.getEndOffset(),
                    entries.getType(), entries.getVarargElementType(), retained));
            }
        }

        @Override public IrExpression visitFunctionAccess(IrFunctionAccessExpression expression) {
            if (expression instanceof IrCall candidate) {
                if (workerJob != null) filterWorkerSnapshot(candidate);
                if (candidate.getSymbol().getOwner().getName().asString().equals("execute") &&
                    isNamedCall(candidate, "kotlin.native.concurrent.Worker.execute", 4) &&
                    candidate.getArguments().get(3) instanceof IrFunctionExpression job)
                    workerJobs.add(job.getFunction());
            }
            if ((insidePropertyAccessor || insideMemberOperator) && expression instanceof IrCall call) {
                var name = IrUtilsKt.getFqNameWhenAvailable(call.getSymbol());
                // A statement stop belongs to its proven accessor frame.
                // Called user functions retain their own hooks.
                if (name != null && name.asString().equals("godot.binding.ScriptBreaks.line")) {
                    return onlyInOwnedFrame(call);
                }
            }
            if (namedLocalBody != null && expression instanceof IrCall statement) {
                var refreshed = refreshLocalStatement(statement);
                if (refreshed != statement) return refreshed;
            }
            var callee = expression.getSymbol().getOwner();
            boolean pairedSelectors = frameFunction != null && callee instanceof IrSimpleFunction simple &&
                simple.isInline() && knownPairedCallbacks(simple);
            var inlineBodies = immediateInlineBodies(expression, pairedSelectors);
            var enclosingInlineBodies = inlineFrameBodies;
            var enclosingResultBodies = scopedResultBodies;
            if (!inlineBodies.isEmpty()) {
                inlineFrameBodies = inlineBodies;
                if (callee instanceof IrSimpleFunction simple &&
                    (inlineBodies.size() > 1 || pairedSelectors || knownEagerCollectionResult(simple) ||
                     knownSequenceTerminalPredicate(simple) || knownSequenceAction(simple) || knownTextCallback(simple) ||
                     knownCollectionAction(simple) || knownCollectionOnEach(simple) ||
                     knownCollectionAccumulation(simple) ||
                     knownCollectionAssociation(simple) || knownGroupingCallbacks(simple, false) ||
                     knownResultCallbacks(simple, false) || knownFallbackCallbacks(simple) || knownExtremaCallbacks(simple))) scopedResultBodies = inlineBodies;
            }
            try {
                expression.transformChildren(this, null);
            } finally {
                inlineFrameBodies = enclosingInlineBodies;
                scopedResultBodies = enclosingResultBodies;
            }
            if (scope == null) return expression;

            var site = site(expression.getStartOffset());
            if (site == null) return expression;
            var args = expression.getArguments();
            var parameters = expression.getSymbol().getOwner().getParameters();
            if (args.size() != parameters.size()) return expression;

            int binaryReceiver = singleOperandReceiver(parameters);
            var operandInvocation = binaryReceiver == 1 && expression instanceof IrCall call
                ? memberOperandInvocation(call, site) : null;
            if (expression instanceof IrCall call) {
                if (args.size() == 1 && isReceiver(parameters.get(0).getKind())) {
                    var operand = args.get(0);
                    var updated = instrumentPrefixBackingFieldUpdate(call, operand);
                    args.set(0, updated == operand ? instrumentPrefixOperand(call, operand, site) : updated);
                    var authored = instrumentScriptValuePrefix(call, operand, site);
                    if (authored != call) return authored;
                } else if (args.size() == 2 && parameters.get(0).getKind() == IrParameterKind.DispatchReceiver &&
                           parameters.get(1).getKind() == IrParameterKind.ExtensionReceiver) {
                    // A member extension still evaluates its dispatch receiver first. The prefix
                    // already applies to the extension operand, so wrap only that argument.
                    args.set(1, instrumentPrefixOperand(call, args.get(1), site));
                } else if (args.size() == 2 || (args.size() == 3 && singleOperandReceiver(parameters) == 1 &&
                                                isAuthorOrderingOperator(call))) {
                    var comparison = instrumentComparisonOperand(call, args.size() - 2);
                    if (comparison != call) return comparison;
                }
            }

            int receiver = -1;
            for (int index = 0; index < args.size(); index++) {
                var parameter = parameters.get(index);
                var kind = parameter.getKind();
                if (isReceiver(kind)) receiver = index;
                if (kind != IrParameterKind.Regular) continue;
                var value = args.get(index);
                if (value instanceof IrVararg vararg) {
                    // Keep the Vararg/Spread nodes intact for Native lowerings.
                    var elements = vararg.getElements();
                    for (int item = 0; item < elements.size(); item++) {
                        if (elements.get(item) instanceof IrExpression element) {
                            var instrumented = continued(element, site.line(), true);
                            if (instrumented == element)
                                instrumented = continuedStructuredArgument(element, site.line(), parameter.getName().asString());
                            elements.set(item, instrumented);
                        } else if (elements.get(item) instanceof IrSpreadElement spread) {
                            spread.setExpression(continuedSpread(spread, site.line()));
                        }
                    }
                } else if (value instanceof IrFunctionExpression lambda &&
                           expression.getSymbol().getOwner().isInline() && !parameter.isNoinline()) {
                    instrumentInlineEntry(lambda, parameter, site.line(), inlineBodies.contains(lambda.getFunction()));
                } else {
                    var binary = binaryReceiver >= 0 && index == binaryReceiver + 1 &&
                        expression instanceof IrCall candidate ? candidate : null;
                    var left = binary == null ? null : args.get(binaryReceiver);
                    var instrumented = expression instanceof IrCall call
                        ? instrumentIndexedArgument(call, receiver, index, value) : value;
                    if (instrumented == value && binary != null) {
                        instrumented = instrumentIndexedCompoundValue(binary, left, value);
                        if (instrumented == value) instrumented = instrumentPropertyCompoundValue(binary, left, value);
                        if (instrumented == value)
                            instrumented = instrumentInfixOperand(binary, left, value);
                        if (instrumented == value) instrumented = instrumentCustomRangeOperand(binary, left, value);
                    }
                    if (instrumented == value && receiver >= 0 && index == args.size() - 1 &&
                        expression instanceof IrCall call) {
                        instrumented = instrumentAssignmentValue(call, value);
                    }
                    if (instrumented == value) {
                        instrumented = binary == null ? continued(value, site.line(), true)
                            : continuedArithmeticOperand(binary, left, value, site.line(), binaryReceiver == 1);
                    }
                    if (instrumented == value)
                        instrumented = continuedStructuredArgument(value, site.line(), parameter.getName().asString());
                    args.set(index, instrumented);
                }
            }
            var authoredReceiver = receiver < 0 ? null : args.get(receiver);
            if (receiver >= 0 && expression instanceof IrCall call && isSelectorCall(call) &&
                (site.prefix().equals(".") || site.prefix().equals("?.") || splitSelector(site))) {
                // The selector's receiver already evaluated before this line. Keep that order, and stay
                // inside the compiler's non-null branch for a safe call. The receiver's exact type survives.
                var value = args.get(receiver);
                if (value != null) {
                    var temporary = scope.createTemporaryVariable(value, "debugReceiver", false,
                        IrDeclarationOrigin.Companion.getIR_TEMPORARY_VARIABLE(), value.getType(),
                        value.getStartOffset(), value.getEndOffset(), false);
                    var read = BuildersKt.IrGetValueImpl(site.offset(), site.offset(), temporary.getSymbol(), null);
                    args.set(receiver, BuildersKt.IrBlockImpl(site.offset(), site.offset(), value.getType(), null,
                        List.of(temporary, continuationCall(site), read)));
                }
            } else if (receiver >= 0 && expression instanceof IrCall call && isMembershipCall(call)) {
                args.set(receiver, instrumentMembershipReceiver(call, args.get(receiver)));
            }
            if (operandInvocation != null) {
                var owner = site(frameFunction.getStartOffset());
                if (owner != null) {
                    args.set(binaryReceiver, preserveMemberArgument(args.get(binaryReceiver), owner, null));
                    args.set(binaryReceiver + 1,
                        preserveMemberArgument(args.get(binaryReceiver + 1), owner, operandInvocation));
                }
            }
            if (!(expression instanceof IrCall call)) return expression;
            var membership = instrumentScriptValueContains(call, authoredReceiver, site);
            return membership == call ? instrumentDirectMethod(call) : membership;
        }

        private Site memberOperandInvocation(IrCall call, Site callSite) {
            if (frameFunction == null || frameFunction.isInline() || insidePropertyAccessor ||
                scope.getScopeOwnerSymbol().getOwner() != frameFunction || call.getSuperQualifierSymbol() != null)
                return null;
            var callee = call.getSymbol().getOwner();
            boolean range = isLongRangeMemberOperator(callee);
            var assignmentOrigin = memberAssignmentOrigin(callee);
            boolean assignment = assignmentOrigin != null;
            var arithmetic = isScriptValueArithmetic(callee) ? VALUE_ARITHMETIC.get(callee.getName().asString()) : null;
            boolean valueArithmetic = arithmetic != null;
            boolean infix = isLongInfixMember(callee);
            boolean valueCompare = isScriptValueCompare(callee);
            boolean explicitMembership = call.getOrigin() == null && isScalarMemberContains(callee);
            if ((!range && !assignment && !valueArithmetic && !infix && !valueCompare && !explicitMembership) ||
                privateMemberOperator(callee) == null ||
                (callee.isInline() && !range && !infix && !assignment && !valueArithmetic && !valueCompare) ||
                callee.isSuspend())
                return null;
            var arguments = call.getArguments();
            var left = arguments.get(1);
            var right = arguments.get(2);
            if (left == null || right == null) return null;
            if (infix) {
                var leftEnd = site(left.getEndOffset());
                var token = matchedInfixOperand(call, leftEnd, right);
                if (token != null) return splitOperandLocation(token.operand());
                if (callee.isInline()) {
                    var position = sameLineInfixInvocation(call, leftEnd, right);
                    if (position != null) return position;
                }
            }
            var kinds = IrStatementOrigin.Companion;
            var origin = call.getOrigin();
            if ((range && (origin == kinds.getRANGE() || origin == kinds.getRANGE_UNTIL())) ||
                (assignment && origin == assignmentOrigin) ||
                (valueArithmetic && (origin == arithmetic.direct() || origin == arithmetic.update()))) {
                // A directly constructed assignment operand is not an IrCall.
                // Require the exact continuation token and the resolved operator.
                var start = (assignment || valueArithmetic) &&
                    right instanceof IrConstructorCall constructor && constructor.getOrigin() == null
                    ? site(right.getStartOffset()) : operatorOperandStart(right);
                var operand = splitOperandSite(start, origin, left.getEndOffset());
                return operand != null ? operand : callSite;
            }
            if (valueCompare && isAuthorOrderingOperator(call)) {
                var operand = splitOperandSite(operatorOperandStart(right), origin, left.getEndOffset());
                if (operand == null) operand = scalarOrderingAlsoOperand(call, left, right);
                return operand != null ? operand : callSite;
            }
            if (origin != null) return null;
            return authoredCallName(callSite, callee.getName().asString(), infix) ? callSite : null;
        }

        private Site sameLineInfixInvocation(IrCall call, Site leftEnd, IrExpression right) {
            // Unlike a continuation hook, restoring a caller may target a statement line.
            var rightStart = site(right.getStartOffset());
            if (leftEnd == null || rightStart == null || leftEnd.line() != rightStart.line() ||
                right.getEndOffset() > call.getEndOffset()) return null;
            var gap = sourceSpan(leftEnd, rightStart);
            if (gap == null) return null;
            // SplitOperands only proves continuations across lines. On one line, use the one
            // actual identifier between the two resolved operand ranges, including escaped infix names.
            var lexer = new KotlinLexer();
            lexer.start(gap);
            var name = call.getSymbol().getOwner().getName().asString();
            boolean matched = false;
            for (var token = lexer.getTokenType(); token != null; lexer.advance(), token = lexer.getTokenType()) {
                if (KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(token)) continue;
                if (matched || token != KtTokens.IDENTIFIER ||
                    !name.equals(unquotedIdentifier(lexer.getTokenText()))) return null;
                matched = true;
            }
            return matched ? rightStart : null;
        }

        private boolean isScalarMemberContains(IrSimpleFunction callee) {
            return callee.getName().asString().equals("contains") && callee.getParameters().size() == 3 &&
                callee.getReturnType().equals(context.getIrBuiltIns().getBooleanType()) &&
                isDebuggerScalar(callee.getParameters().get(2).getType());
        }

        private IrExpression preserveMemberArgument(IrExpression value, Site owner, Site invocation) {
            var types = context.getIrBuiltIns();
            int o = value.getStartOffset();
            int end = value.getEndOffset();
            var save = BuildersKt.IrCallImpl(o, o, saveScope.getOwner().getReturnType(), saveScope, 0, null, null);
            setFrameIdentityArguments(save, frameFunction, owner);
            var saved = scope.createTemporaryVariable(save, "operandCaller", false,
                IrDeclarationOrigin.Companion.getIR_TEMPORARY_VARIABLE(), save.getType(), o, o, false);
            var restore = BuildersKt.IrCallImpl(o, o, types.getUnitType(), restoreScope, 0, null, null);
            restore.getArguments().set(0, BuildersKt.IrGetValueImpl(o, o, saved.getSymbol(), null));
            var guarded = BuildersKt.IrTryImpl(o, end, value.getType(), value, List.of(), restore);
            // Operand helper hooks may temporarily report their own lines in the caller. Restore
            // its lexical snapshot even on exceptions. Pin the invocation only if the RHS returns.
            if (invocation == null)
                return BuildersKt.IrBlockImpl(o, end, value.getType(), null, List.of(saved, guarded));
            var evaluated = scope.createTemporaryVariable(guarded, "memberOperand", false,
                IrDeclarationOrigin.Companion.getIR_TEMPORARY_VARIABLE(), value.getType(), o, end, false);
            var position = BuildersKt.IrCallImpl(o, o, types.getUnitType(), positionScope, 0, null, null);
            setFrameIdentityArguments(position, frameFunction, owner);
            position.getArguments().set(3, BuildersKt.IrConstImpl(o, o, types.getIntType(),
                IrConstKind.Int.INSTANCE, invocation.line() + 1));
            var result = BuildersKt.IrGetValueImpl(o, end, evaluated.getSymbol(), null);
            return BuildersKt.IrBlockImpl(o, end, value.getType(), null, List.of(saved, evaluated, position, result));
        }

        private IrExpression instrumentDirectMethod(IrCall call) {
            if (frameFunction == null || insidePropertyAccessor || scope.getScopeOwnerSymbol().getOwner() != frameFunction ||
                call.getOrigin() != null || call.getSuperQualifierSymbol() != null) return call;
            var callee = call.getSymbol().getOwner();
            var receiver = call.getDispatchReceiver();
            if (!(callee.getParent() instanceof IrClass owner) || frameFunction.getParent() != owner ||
                callee.getVisibility() != DescriptorVisibilities.PUBLIC || callee.getModality() != Modality.FINAL ||
                callee.getCorrespondingPropertySymbol() != null || !callee.getOverriddenSymbols().isEmpty() ||
                callee.isInline() || callee.isSuspend() || callee.isOperator() || callee.getName().isSpecial() ||
                !isDebuggerScalar(callee.getReturnType()) || receiver == null ||
                !isClassOrDerivedFrom(receiver.getType(), "godot.scripting.GodotScript")) return call;
            var parameters = callee.getParameters();
            var arguments = call.getArguments();
            if (parameters.isEmpty() || parameters.get(0).getKind() != IrParameterKind.DispatchReceiver ||
                arguments.size() != parameters.size() || arguments.get(0) != receiver) return call;
            for (int index = 1; index < parameters.size(); index++) {
                var parameter = parameters.get(index);
                if (parameter.getKind() != IrParameterKind.Regular || parameter.getName().isSpecial() ||
                    parameter.getVarargElementType() != null || !isDebuggerScalar(parameter.getType()) ||
                    (arguments.get(index) == null && literalDirectDefault(parameter) == null)) return call;
            }

            var invoke = site(call.getStartOffset());
            var declaration = site(callee.getStartOffset());
            var caller = site(frameFunction.getStartOffset());
            var name = callee.getName().asString();
            if (caller == null || !authoredCallName(invoke, name) || !authoredExpressionFunction(callee, declaration, name))
                return call;
            return wrapDirectMethod(call, declaration, caller, invoke, parameters, null);
        }

        private IrExpression instrumentScriptValuePrefix(IrCall call, IrExpression operand, Site callSite) {
            if (frameFunction == null || frameFunction.isInline() || insidePropertyAccessor || insideMemberOperator ||
                scope.getScopeOwnerSymbol().getOwner() != frameFunction || call.getOrigin() != null ||
                call.getSuperQualifierSymbol() != null || operand == null) return call;
            var function = call.getSymbol().getOwner();
            var parameters = function.getParameters();
            if (!function.isOperator() || function.getModality() != Modality.FINAL ||
                function.isInline() || function.isSuspend() ||
                !function.getTypeParameters().isEmpty() || parameters.size() != 1 ||
                parameters.get(0).getKind() != IrParameterKind.DispatchReceiver) return call;
            var receiver = parameters.get(0).getType();
            var name = function.getName().asString();
            var expected = switch (name) {
                case "not" -> context.getIrBuiltIns().getBooleanType();
                case "unaryMinus", "unaryPlus" -> receiver;
                default -> null;
            };
            if (!function.getReturnType().equals(expected) || function.getParent() != IrTypesKt.getClass(receiver) ||
                !isPrivateScriptValue(receiver, function)) return call;
            var owner = scriptValueCallOwner(function);
            if (owner == null) return call;
            var invocation = prefixOperandLocation(call, operand, callSite);
            if (invocation == null && authoredCallName(callSite, name)) invocation = callSite;
            var declaration = site(function.getStartOffset());
            var caller = site(frameFunction.getStartOffset());
            if (invocation == null || declaration == null || caller == null) return call;
            return wrapDirectMethod(call, declaration, caller, invocation, parameters, owner);
        }

        private IrValueParameter scriptValueCallOwner(IrSimpleFunction function) {
            var ownerParameters = frameFunction.getParameters();
            if (ownerParameters.isEmpty()) return null;
            var owner = ownerParameters.get(0);
            return owner.getKind() == IrParameterKind.DispatchReceiver &&
                isClassOrDerivedFrom(owner.getType(), "godot.scripting.GodotScript") &&
                IrUtilsKt.getFileOrNull(frameFunction) == IrUtilsKt.getFileOrNull(function) ? owner : null;
        }

        private IrExpression instrumentScriptValueContains(IrCall call, IrExpression operand, Site callSite) {
            if (operand == null || frameFunction == null || frameFunction.isInline() || insidePropertyAccessor ||
                insideMemberOperator || scope.getScopeOwnerSymbol().getOwner() != frameFunction ||
                call.getSuperQualifierSymbol() != null) return call;
            var function = call.getSymbol().getOwner();
            if (!function.isOperator() || !function.getName().asString().equals("contains") ||
                function.getModality() != Modality.FINAL || function.isInline() || function.isSuspend() ||
                !function.getTypeParameters().isEmpty()) return call;
            var types = context.getIrBuiltIns();
            var parameters = function.getParameters();
            if (parameters.size() != 2 || parameters.get(0).getKind() != IrParameterKind.DispatchReceiver ||
                parameters.get(1).getKind() != IrParameterKind.Regular || parameters.get(1).getName().isSpecial() ||
                parameters.get(1).getVarargElementType() != null ||
                !parameters.get(1).getType().equals(types.getLongType()) ||
                !function.getReturnType().equals(types.getBooleanType()) || call.getArguments().get(1) == null)
                return call;
            var receiver = parameters.get(0).getType();
            if (function.getParent() != IrTypesKt.getClass(receiver) || !isPrivateScriptValue(receiver, function))
                return call;
            var owner = scriptValueCallOwner(function);
            if (owner == null) return call;
            Site invocation = null;
            if (isMembershipCall(call)) {
                var proof = splitOperandToken(operatorOperandStart(operand));
                // A real left operand distinguishes this expression from lowered when labels.
                if (proof != null && proof.leftEnd() != null && proof.origin() == call.getOrigin())
                    invocation = splitOperandLocation(proof.operand());
            } else if (call.getOrigin() == null && authoredCallName(callSite, "contains")) {
                invocation = callSite;
            }
            var declaration = site(function.getStartOffset());
            var caller = site(frameFunction.getStartOffset());
            if (invocation == null || declaration == null || caller == null) return call;
            // The IR order is receiver then tested value, even in reversed source syntax.
            return wrapDirectMethod(call, declaration, caller, invocation, parameters, owner);
        }

        private boolean authoredCallName(Site location, String name) {
            return authoredCallName(location, name, false);
        }

        private boolean authoredCallName(Site location, String name, boolean escaped) {
            if (location == null) return false;
            var lexer = new KotlinLexer();
            lexer.start(lines.get(location.line()).substring(entry.getColumnNumber(location.offset())));
            if (lexer.getTokenType() != KtTokens.IDENTIFIER) return false;
            var raw = lexer.getTokenText();
            if (!name.equals(escaped ? unquotedIdentifier(raw) : raw)) return false;
            lexer.advance();
            while (lexer.getTokenType() != null &&
                KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(lexer.getTokenType())) lexer.advance();
            return lexer.getTokenType() == KtTokens.LPAR;
        }

        private boolean authoredExpressionFunction(IrSimpleFunction function, Site declaration, String name) {
            if (declaration == null || !(function.getBody() instanceof IrBlockBody block) ||
                block.getStatements().size() != 1 || !(block.getStatements().get(0) instanceof IrReturn returned) ||
                returned.getReturnTargetSymbol() != function.getSymbol()) return false;
            var operand = site(returned.getValue().getStartOffset());
            var header = sourceSpan(declaration, operand);
            if (header == null) return false;
            var lexer = new KotlinLexer();
            lexer.start(header);
            IElementType terminal = null;
            int prefix = 0;
            for (var token = lexer.getTokenType(); token != null; lexer.advance(), token = lexer.getTokenType()) {
                if (KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(token)) continue;
                if (prefix == 0 && token == KtTokens.PUBLIC_KEYWORD) continue;
                if (prefix == 0 ? token != KtTokens.FUN_KEYWORD :
                    prefix == 1 && (token != KtTokens.IDENTIFIER || !name.equals(lexer.getTokenText()))) return false;
                prefix++;
                terminal = token;
            }
            return prefix > 2 && terminal == KtTokens.EQ;
        }

        private static IrConst literalDirectDefault(IrValueParameter parameter) {
            var defaultValue = parameter.getDefaultValue();
            return defaultValue != null && defaultValue.getExpression() instanceof IrConst literal &&
                literal.getValue() != null && literal.getType().equals(parameter.getType()) ? literal : null;
        }

        private IrExpression wrapDirectMethod(IrCall call, Site declaration, Site caller, Site invoke,
                                              List<IrValueParameter> parameters, IrValueParameter scriptOwner) {
            var types = context.getIrBuiltIns();
            int offset = call.getStartOffset();
            int end = call.getEndOffset();
            var begin = BuildersKt.IrCallImpl(offset, offset, beginDirectMethod.getOwner().getReturnType(),
                beginDirectMethod, 0, null, null);
            var arguments = call.getArguments();
            var body = new ArrayList<IrStatement>();
            var fields = new ArrayList<IrVarargElement>();
            // FIR has already ordered the explicit inputs. Copy only proven literal defaults
            // into the debugger, leaving omitted slots to the original Kotlin call.
            for (int index = 0; index < arguments.size(); index++) {
                var argument = arguments.get(index);
                IrExpression value;
                if (argument == null) {
                    var literal = literalDirectDefault(parameters.get(index));
                    value = BuildersKt.IrConstImpl(offset, offset, literal.getType(), literal.getKind(),
                        literal.getValue());
                } else {
                    var temporary = scope.createTemporaryVariable(argument, "debugArgument", false,
                        IrDeclarationOrigin.Companion.getIR_TEMPORARY_VARIABLE(), argument.getType(),
                        argument.getStartOffset(), argument.getEndOffset(), false);
                    body.add(temporary);
                    arguments.set(index, BuildersKt.IrGetValueImpl(offset, offset, temporary.getSymbol(), null));
                    value = BuildersKt.IrGetValueImpl(offset, offset, temporary.getSymbol(), null);
                }
                var any = types.getAnyNType();
                var debugValue = BuildersKt.IrTypeOperatorCallImpl(offset, offset, any, IrTypeOperator.IMPLICIT_CAST,
                    any, value);
                if (index == 0) {
                    // A proven value operator uses the active script for frame ownership.
                    // Its Kotlin receiver is evaluated once and is never passed to the debugger.
                    begin.getArguments().set(0, scriptOwner == null ? debugValue : boxedAccessorValue(scriptOwner, offset));
                } else {
                    fields.add(IrConstImpl.Companion.string(offset, offset, types.getStringType(),
                        parameters.get(index).getName().asString()));
                    fields.add(debugValue);
                }
            }
            begin.getArguments().set(1, IrConstImpl.Companion.string(offset, offset, types.getStringType(), source));
            begin.getArguments().set(2, IrConstImpl.Companion.string(offset, offset, types.getStringType(),
                call.getSymbol().getOwner().getName().asString()));
            begin.getArguments().set(3, BuildersKt.IrConstImpl(offset, offset, types.getIntType(),
                IrConstKind.Int.INSTANCE, declaration.line() + 1));
            begin.getArguments().set(4, IrConstImpl.Companion.string(offset, offset, types.getStringType(),
                frameFunction.getName().asString()));
            begin.getArguments().set(5, BuildersKt.IrConstImpl(offset, offset, types.getIntType(),
                IrConstKind.Int.INSTANCE, caller.line() + 1));
            begin.getArguments().set(6, BuildersKt.IrConstImpl(offset, offset, types.getIntType(),
                IrConstKind.Int.INSTANCE, invoke.line() + 1));
            var arrayType = beginDirectMethod.getOwner().getParameters().get(7).getType();
            begin.getArguments().set(7, BuildersKt.IrVarargImpl(offset, offset, arrayType, types.getAnyNType(), fields));
            var token = scope.createTemporaryVariable(activeDebugEntry(begin), "debugDirectFrame", false,
                IrDeclarationOrigin.Companion.getIR_TEMPORARY_VARIABLE(), begin.getType(), offset, offset, false);
            body.add(token);
            var finish = BuildersKt.IrCallImpl(offset, offset, types.getUnitType(), endAuthoredFrame, 0, null, null);
            finish.getArguments().set(0, BuildersKt.IrGetValueImpl(offset, offset, token.getSymbol(), null));
            body.add(BuildersKt.IrTryImpl(offset, end, call.getType(), call, List.of(), finish));
            return BuildersKt.IrBlockImpl(offset, end, call.getType(), null, body);
        }

        private IrExpression continuedSpread(IrSpreadElement spread, int callLine) {
            var value = spread.getExpression();
            var instrumented = continued(value, callLine, true, "*");
            if (instrumented != value || frameFunction == null || frameFunction.isInline()) return instrumented;
            var operand = operatorOperandStart(value);
            var proof = splitOperandToken(operand);
            var star = site(spread.getStartOffset());
            if (proof == null || proof.origin() != IrStatementOrigin.Companion.getMUL() || star == null ||
                !proof.operator().equals(new SourcePosition(star.line(), entry.getColumnNumber(star.offset()))))
                return value;
            // The star belongs to this resolved spread, so wrapping its operand
            // keeps the compiler's spread and subsequent vararg evaluation intact.
            var location = star.line() > callLine ? splitOperandLocation(proof.operator())
                : splitOperandLocation(proof.operand());
            return location == null ? value : instrument(value, location);
        }

        private IrExpression instrumentIndexedArgument(IrCall call, int receiverIndex, int argumentIndex,
                                                       IrExpression index) {
            if (receiverIndex < 0) return index;
            var origin = call.getOrigin();
            var kinds = IrStatementOrigin.Companion;
            String expected;
            if (origin == kinds.getGET_ARRAY_ELEMENT()) {
                expected = "get";
            } else if (origin == kinds.getEQ() && argumentIndex < call.getArguments().size() - 1) {
                // The final setter argument is the assigned value. Keep its
                // separate continuation proof and leave it after every index.
                expected = "set";
            } else {
                return index;
            }
            var function = call.getSymbol().getOwner();
            if (!function.isOperator() || !function.getName().asString().equals(expected)) return index;
            var location = groupedIndexLocation(call.getArguments().get(receiverIndex), index);
            return location == null ? index : instrument(index, location);
        }

        private IrExpression instrumentIndexedCompoundValue(IrCall operation, IrExpression left, IrExpression value) {
            var origin = operation.getOrigin();
            if (origin == null || !INDEXED_UPDATES.contains(origin) || frameFunction == null || frameFunction.isInline() ||
                !operation.getSymbol().getOwner().isOperator() ||
                !(left instanceof IrCall getter)) return value;
            var function = getter.getSymbol().getOwner();
            if ((getter.getOrigin() != origin && getter.getOrigin() != IrStatementOrigin.Companion.getGET_ARRAY_ELEMENT()) ||
                !function.isOperator() || !function.getName().asString().equals("get")) return value;

            var start = splitOperandStart(value);
            if (start == null) start = structuredValueStart(value);
            var proof = splitOperandToken(start);
            var end = site(getter.getEndOffset());
            if (proof == null || proof.origin() != origin || end == null || proof.leftEnd() == null) return value;
            if (!matchesGroupedReceiverEnd(end, proof.leftEnd()) || !endsAtBracket(getter, end)) return value;
            var location = splitOperandLocation(proof.operand());
            // The resolved bracket getter is evaluated before this RHS, including
            // getters whose result implements the in-place assignment operator.
            return location == null ? value : instrument(value, location);
        }

        private boolean endsAtBracket(IrCall getter, Site end) {
            int column = entry.getColumnNumber(end.offset());
            var line = lines.get(end.line());
            if (column <= 0 || column > line.length()) return false;
            if (line.charAt(column - 1) == ']') return true;

            // Writeback getters can reuse the entire grouped lvalue span.
            // Strip only trivia and closing groups from the end of that span.
            var span = sourceSpan(site(getter.getStartOffset()), end);
            if (span == null) return false;
            var lexer = new KotlinLexer();
            lexer.start(span);
            IElementType terminal = null;
            for (var token = lexer.getTokenType(); token != null; lexer.advance(), token = lexer.getTokenType()) {
                if (token != KtTokens.RPAR && !KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(token))
                    terminal = token;
            }
            return terminal == KtTokens.RBRACKET;
        }

        private IrExpression instrumentPropertyCompoundValue(IrCall operation, IrExpression left, IrExpression value) {
            var origin = operation.getOrigin();
            if (origin == null || !INDEXED_UPDATES.contains(origin) || frameFunction == null || frameFunction.isInline() ||
                !operation.getSymbol().getOwner().isOperator()) return value;
            if (left instanceof IrGetField field) {
                var location = backingFieldOperandLocation(field, origin, value);
                // Hook the right operand in the existing call. The backing read and argument
                // evaluation still precede the native operator and any enclosing field writeback.
                return location == null ? value : instrument(value, location);
            }
            if (!(left instanceof IrCall getter) || !isPropertyGetter(getter)) return value;
            var proof = splitOperandToken(operatorOperandStart(value));
            var end = site(getter.getEndOffset());
            if (proof == null || proof.origin() != origin || end == null || proof.leftEnd() == null ||
                !matchesGroupedReceiverEnd(end, proof.leftEnd())) return value;
            var location = splitOperandLocation(proof.operand());
            // Leave the getter on the left edge and the setter or in-place
            // operator after the authored RHS. Safe calls still own this edge.
            return location == null ? value : instrument(value, location);
        }

        private static boolean isPropertyGetter(IrCall getter) {
            var function = getter.getSymbol().getOwner();
            var property = function.getCorrespondingPropertySymbol();
            return property != null && property.isBound() && property.getOwner().getGetter() == function;
        }

        private Site groupedIndexLocation(IrExpression receiver, IrExpression index) {
            if (receiver == null || frameFunction == null || frameFunction.isInline()) return null;
            var receiverEnd = site(receiver.getEndOffset());
            var indexStart = splitOperandStart(index);
            if (indexStart == null) indexStart = structuredValueStart(index);
            if (receiverEnd == null || indexStart == null) return null;
            var proof = splitOperators.indexOperands().get(
                new SourcePosition(indexStart.line(), entry.getColumnNumber(indexStart.offset())));
            if (proof == null || !matchesGroupedReceiverEnd(receiverEnd, proof.receiverEnd())) return null;
            return splitOperandLocation(proof.group());
        }

        private IrExpression instrumentMembershipReceiver(IrCall call, IrExpression receiver) {
            var proof = splitOperandToken(operatorOperandStart(receiver));
            if (proof == null || proof.origin() != call.getOrigin()) return receiver;
            var location = splitOperandLocation(proof.operand());
            if (location == null) return receiver;
            // Keep the plain legacy shape in helpers which can act as
            // compiler evidence for the caller's inline scope.
            if (frameFunction == null || frameFunction.isInline()) {
                var legacy = expressionSite(receiver);
                if (legacy == null || location.offset() != legacy.offset()) return receiver;
            }

            // The authored right operand is the resolved contains receiver.
            // Keep both operands and any outer negation in their compiler order.
            return instrument(receiver, location);
        }

        private IrExpression instrumentAssignmentValue(IrCall call, IrExpression value) {
            var assignment = IrStatementOrigin.Companion.getEQ();
            if (call.getOrigin() != assignment || call.getSuperQualifierSymbol() != null) return value;
            var function = call.getSymbol().getOwner();
            var property = function.getCorrespondingPropertySymbol();
            boolean setter = property != null && property.isBound() && property.getOwner().getSetter() == function;
            boolean indexed = function.isOperator() && function.getName().asString().equals("set") &&
                call.getArguments().size() >= 3;
            if (!setter && !indexed) return value;
            // The compiler's assignment call already evaluates the receiver and
            // indices before its final value. Keep the hook on that final edge.
            var location = splitOperandSite(operatorOperandStart(value), assignment, call.getStartOffset());
            return location == null ? value : instrument(value, location);
        }

        private IrExpression continuedArithmeticOperand(IrCall call, IrExpression left, IrExpression value, int callLine,
                                                        boolean memberExtension) {
            var origin = call.getOrigin();
            if (origin == null || left == null || !call.getSymbol().getOwner().isOperator() ||
                !ARITHMETIC_OPERATORS.contains(origin) &&
                !(INDEXED_UPDATES.contains(origin) && left instanceof IrGetValue read &&
                  isAuthoredLocal(read.getSymbol()))) return continued(value, callLine, true);
            // Preserve the original receiver read, invocation and write. The
            // grouped value is evaluated in place, including exceptional edges.
            if (frameFunction != null && !frameFunction.isInline()) {
                var start = memberExtension ? operatorOperandStart(value) : structuredValueStart(value);
                var location = splitOperandSite(start, origin, left.getEndOffset());
                if (location != null) return instrument(value, location);
            }
            var legacy = continued(value, callLine, true);
            return legacy == value ? instrumentSplitOperand(value, origin, left.getEndOffset()) : legacy;
        }

        private IrExpression instrumentPrefixBackingFieldUpdate(IrCall call, IrExpression operand) {
            var origin = call.getOrigin();
            var function = call.getSymbol().getOwner();
            if (!(operand instanceof IrGetField field) || !function.isOperator()) return operand;
            var name = function.getName().asString();
            if (!(origin == IrStatementOrigin.Companion.getPREFIX_INCR() && name.equals("inc")) &&
                !(origin == IrStatementOrigin.Companion.getPREFIX_DECR() && name.equals("dec"))) return operand;
            var read = ownBackingFieldSite(field);
            if (read == null) return operand;
            var proof = splitOperandToken(read);
            if (proof == null || proof.origin() != origin) return operand;
            var location = splitOperandLocation(proof.operand());
            // Instrument the input to inc/dec. The write and any synthetic reread
            // stay in the compiler's original order and cannot stop a second time.
            return location == null ? operand : instrument(operand, location);
        }

        private IrExpression instrumentPrefixOperand(IrCall call, IrExpression operand, Site operator) {
            var location = prefixOperandLocation(call, operand, operator);
            return location == null ? operand : instrument(operand, location);
        }

        private Site prefixOperandLocation(IrCall call, IrExpression operand, Site operator) {
            // As with split comparisons, preserve inline-helper IR used for
            // proving an exactly-once call into the author's lambda.
            if (frameFunction == null || frameFunction.isInline() || operand == null ||
                operand.getStartOffset() <= call.getStartOffset() || operand.getEndOffset() > call.getEndOffset())
                return null;
            var function = call.getSymbol().getOwner();
            if (!function.isOperator() || call.getOrigin() != null) return null;
            var kinds = IrStatementOrigin.Companion;
            var expected = switch (function.getName().asString()) {
                case "unaryPlus" -> kinds.getPLUS();
                case "unaryMinus" -> kinds.getMINUS();
                case "not" -> kinds.getEXCL();
                default -> null;
            };
            if (expected == null) return null;

            // FIR represents prefix notation as a receiver call without an origin.
            // Prove the exact prefix token so explicit .not()/.unaryMinus() calls
            // and neighboring binary operators cannot acquire this breakpoint.
            var proof = splitOperandToken(operatorOperandStart(operand));
            var operatorPosition = new SourcePosition(operator.line(), entry.getColumnNumber(operator.offset()));
            if (proof == null || proof.origin() != expected || !proof.operator().equals(operatorPosition))
                return null;
            return splitOperandLocation(proof.operand());
        }

        private IrExpression instrumentComparisonOperand(IrCall call, int leftIndex) {
            // Inline helper bodies also serve as the compiler proof that a
            // caller's lambda runs exactly once. Preserve that analyzable IR.
            if (frameFunction == null || frameFunction.isInline()) return call;
            var origin = call.getOrigin();
            var kinds = IrStatementOrigin.Companion;
            var types = context.getIrBuiltIns();
            var symbol = call.getSymbol();
            var args = call.getArguments();
            int rightIndex = leftIndex + 1;
            var left = args.get(leftIndex);
            var right = args.get(rightIndex);
            if (left == null || right == null || right.getEndOffset() > call.getEndOffset()) return call;

            boolean equality = origin == kinds.getEQEQ() || origin == kinds.getEXCLEQ();
            boolean identity = origin == kinds.getEQEQEQ() || origin == kinds.getEXCLEQEQ();
            if (equality) {
                if (symbol != types.getEqeqSymbol() &&
                    !types.getIeee754equalsFunByOperandType().containsValue(symbol)) return call;
            } else if (identity) {
                if (symbol != types.getEqeqeqSymbol()) return call;
            } else if (!isResolvedOrderingComparison(call, left, right)) {
                return call;
            }

            var location = splitOperandSite(operatorOperandStart(right), origin, left.getEndOffset());
            if (location == null && !(equality || identity))
                location = scalarOrderingAlsoOperand(call, left, right);
            if (location == null) return call;
            // Keep the resolved operation and evaluate its RHS once, after the LHS.
            if (!(equality || identity) || !isNullConstant(right)) {
                args.set(rightIndex, instrument(right, location));
                return call;
            }
            // Kotlin/Native recognizes a literal null before lowering equality.
            // Do not obscure it and accidentally dispatch a user equals(null).
            if (isNullConstant(left)) return instrument(call, location);
            var temporary = scope.createTemporaryVariable(left, "debugComparisonLeft", false,
                IrDeclarationOrigin.Companion.getIR_TEMPORARY_VARIABLE(), left.getType(),
                left.getStartOffset(), left.getEndOffset(), false);
            args.set(leftIndex, BuildersKt.IrGetValueImpl(left.getStartOffset(), left.getEndOffset(),
                temporary.getSymbol(), null));
            return BuildersKt.IrBlockImpl(call.getStartOffset(), call.getEndOffset(), call.getType(), null,
                List.of(temporary, continuationCall(location), call));
        }

        private Site scalarOrderingAlsoOperand(IrCall comparison, IrExpression left, IrExpression right) {
            var operator = comparison.getSymbol().getOwner();
            if (!isAuthorOrderingOperator(comparison) || privateMemberOperator(operator) == null ||
                operator.isInline() || !(right instanceof IrCall also) || also.getDispatchReceiver() != null)
                return null;
            var name = IrUtilsKt.getFqNameWhenAvailable(also.getSymbol());
            if (name == null || !name.asString().equals("kotlin.also")) return null;
            var parameters = also.getSymbol().getOwner().getParameters();
            if (parameters.size() != 2 || also.getArguments().size() != 2 ||
                parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                parameters.get(1).getKind() != IrParameterKind.Regular) return null;
            var receiver = expressionSite(also.getArguments().get(0));
            var selector = site(also.getStartOffset());
            var leftEnd = site(left.getEndOffset());
            if (receiver == null || selector == null || leftEnd == null ||
                receiver.line() != selector.line() || receiver.offset() > selector.offset()) return null;
            var proof = splitOperandToken(receiver);
            // A qualified standard extension may start at its selector in IR. Use its
            // receiver only when the lexer ties it to this resolved comparison's operator.
            if (proof == null || proof.origin() != comparison.getOrigin() || proof.leftEnd() == null ||
                !matchesGroupedReceiverEnd(leftEnd, proof.leftEnd())) return null;
            return splitOperandLocation(proof.operand());
        }

        private static boolean isAuthorOrderingOperator(IrCall call) {
            var callee = call.getSymbol().getOwner();
            return callee.isOperator() && callee.getName().asString().equals("compareTo");
        }

        private boolean isResolvedOrderingComparison(IrCall call, IrExpression left, IrExpression right) {
            var origin = call.getOrigin();
            var kinds = IrStatementOrigin.Companion;
            if (origin != kinds.getLT() && origin != kinds.getGT() &&
                origin != kinds.getLTEQ() && origin != kinds.getGTEQ()) return false;
            var callee = call.getSymbol().getOwner();
            if (isAuthorOrderingOperator(call)) return singleOperandReceiver(callee.getParameters()) >= 0;
            // An overloaded comparison has an outer intrinsic against synthetic zero.
            if (left instanceof IrCall compareTo && compareTo.getOrigin() == origin &&
                compareTo.getSymbol().getOwner().getName().asString().equals("compareTo") &&
                right instanceof IrConst constant && Integer.valueOf(0).equals(constant.getValue())) return false;
            if (!(left.getType() instanceof IrSimpleType simple)) return false;
            var types = context.getIrBuiltIns();
            var classifier = simple.getClassifier();
            var expected = origin == kinds.getLT() ? types.getLessFunByOperandType().get(classifier) :
                origin == kinds.getGT() ? types.getGreaterFunByOperandType().get(classifier) :
                origin == kinds.getLTEQ() ? types.getLessOrEqualFunByOperandType().get(classifier) :
                    types.getGreaterOrEqualFunByOperandType().get(classifier);
            return call.getSymbol() == expected;
        }

        private static boolean isAuthoredLocal(IrValueSymbol symbol) {
            return symbol.getOwner() instanceof IrVariable variable &&
                variable.getOrigin() == IrDeclarationOrigin.Companion.getDEFINED();
        }

        private static String unquotedIdentifier(String spelling) {
            return spelling.length() > 1 && spelling.startsWith("`") && spelling.endsWith("`")
                ? spelling.substring(1, spelling.length() - 1) : spelling;
        }

        private InfixOperandToken matchedInfixOperand(IrCall call, Site leftEnd, IrExpression value) {
            var function = call.getSymbol().getOwner();
            if (!function.isInfix() || leftEnd == null || value == null) return null;
            var right = operatorOperandStart(value);
            if (right == null) return null;
            var token = splitOperators.infixOperands().get(
                new SourcePosition(right.line(), entry.getColumnNumber(right.offset())));
            if (token == null || !matchesGroupedReceiverEnd(leftEnd, token.receiverEnd()) ||
                value.getEndOffset() > call.getEndOffset() ||
                !unquotedIdentifier(token.spelling()).equals(function.getName().asString())) return null;
            return token;
        }

        private IrExpression instrumentInfixOperand(IrCall call, IrExpression left, IrExpression value) {
            if (left == null) return value;
            var leftEnd = site(left.getEndOffset());
            var token = matchedInfixOperand(call, leftEnd, value);
            if (token == null) return value;
            var receiverEnd = new SourcePosition(leftEnd.line(), entry.getColumnNumber(leftEnd.offset()));

            // Do not extend hooks inside inline helpers that supply the proof
            // for a caller's live callback scope.
            if ((frameFunction == null || frameFunction.isInline()) &&
                (token.grouped() || !receiverEnd.equals(token.receiverEnd()) ||
                    !lines.get(leftEnd.line()).substring(receiverEnd.column(), token.operator().column()).isBlank()))
                return value;

            // The lexical receiver ends at the resolved receiver's boundary.
            // Keep its evaluation ahead of the hook at the first authored RHS token.
            var location = splitOperandLocation(token.operand());
            return location == null ? value : instrument(value, location);
        }

        private IrExpression instrumentCustomRangeOperand(IrCall call, IrExpression lower, IrExpression value) {
            var origin = call.getOrigin();
            boolean closed = origin == IrStatementOrigin.Companion.getRANGE();
            if (!closed && origin != IrStatementOrigin.Companion.getRANGE_UNTIL()) return value;
            var function = call.getSymbol().getOwner();
            var functionFile = IrUtilsKt.getFileOrNull(function);
            if (functionFile == null || !scriptFiles.contains(functionFile) || !function.isOperator() ||
                !function.getName().asString().equals(closed ? "rangeTo" : "rangeUntil")) return value;
            var location = lower == null ? null : splitOperandSite(operatorOperandStart(value), origin, lower.getEndOffset());
            if (location == null) return value;
            if (frameFunction == null || frameFunction.isInline()) {
                var legacy = expressionSite(value);
                if (legacy == null || legacy.offset() != location.offset()) return value;
            }

            // Stop before the original upper endpoint. The resolved call still
            // evaluates the lower endpoint first and invokes the same overload.
            return instrument(value, location);
        }

        private List<IrFunction> immediateInlineBodies(IrFunctionAccessExpression expression, boolean pairedSelectors) {
            if (frameFunction == null || !(expression instanceof IrCall call)) return List.of();
            var args = call.getArguments();
            var callee = call.getSymbol().getOwner();
            var parameters = callee.getParameters();
            if (!callee.isInline() || callee.isSuspend() || args.size() != parameters.size()) return List.of();
            boolean standardCallback = !pairedSelectors && knownImmediateStdlibCallback(callee);
            var selectors = pairedSelectors ? new ArrayList<IrFunction>(2) : null;
            var authored = !pairedSelectors && !standardCallback ? new LinkedHashMap<IrValueParameter, IrFunction>() : null;
            for (int index = 0; index < args.size(); index++) {
                if (!(args.get(index) instanceof IrFunctionExpression lambda) ||
                    IrUtilsKt.isSuspend(lambda.getFunction().getSymbol())) continue;
                var block = parameters.get(index);
                if (!eligibleScriptInlineBlock(block) || block.isCrossinline() && (standardCallback || pairedSelectors))
                    continue;
                var start = site(lambda.getStartOffset());
                if (start == null) continue;
                var tail = lines.get(start.line()).substring(entry.getColumnNumber(start.offset()));
                if (!tail.startsWith("{") || tail.substring(1).stripLeading()
                        .startsWith("if (godot.binding.ScriptBreaks.on)")) continue;
                if (pairedSelectors) {
                    selectors.add(lambda.getFunction());
                    continue;
                }
                // The one-selector stdlib operations take the final callback.
                // A script helper can invoke a callback at any proven regular position.
                if (standardCallback ? index == args.size() - 1
                    : invokesScriptBlockOnce(new InlineCall(call, null), block, new HashSet<>())) {
                    return List.of(lambda.getFunction());
                }
                if (authored != null) authored.put(block, lambda.getFunction());
            }
            if (authored != null && authored.size() == 2 &&
                selectsOneAuthoredCallback(new InlineCall(call, null), authored.keySet()))
                return List.copyOf(authored.values());
            return selectors == null ? List.of() : selectors;
        }

        private boolean selectsOneAuthoredCallback(InlineCall call, Set<IrValueParameter> candidates) {
            var callee = call.callee();
            var file = IrUtilsKt.getFileOrNull(callee);
            if (file == null || !scriptFiles.contains(file)) return false;

            IrExpression value;
            if (callee.getBody() instanceof IrExpressionBody expression) {
                value = expression.getExpression();
            } else if (callee.getBody() instanceof IrBlockBody body) {
                var statements = body.getStatements();
                int last = statements.size() - 1;
                if (last < 0 || !(statements.get(last) instanceof IrReturn returned) ||
                    returned.getReturnTargetSymbol() != callee.getSymbol() ||
                    !statements.subList(0, last).stream().allMatch(statement ->
                        isGeneratedStatementHook(statement, callee, Set.of()))) return false;
                value = returned.getValue();
            } else {
                return false;
            }
            var selected = new HashSet<IrValueParameter>();
            return selectsAuthoredCallbackOnEveryPath(value, call, candidates, selected, Set.of()) &&
                selected.equals(candidates);
        }

        private boolean selectsAuthoredCallbackOnEveryPath(IrExpression value, InlineCall call,
                                                           Set<IrValueParameter> candidates, Set<IrValueParameter> selected,
                                                           Set<IrValueSymbol> forwarded) {
            if (value instanceof IrBlock lowered && lowered.getOrigin() == IrStatementOrigin.Companion.getWHEN()) {
                var subject = whenSubject(lowered);
                if (subject == null || !isPureWhenSubject(subject, call, forwarded)) return false;

                // The cached subject is evaluated once and is available only inside this when.
                var scoped = new HashSet<>(forwarded);
                scoped.add(subject.getSymbol());
                var choice = (IrWhen) lowered.getStatements().get(1);
                return isPureChoice(choice, guard -> isSubjectCase(guard, subject, call),
                    branch -> selectsAuthoredCallbackOnEveryPath(branch, call, candidates, selected, scoped));
            }
            if (value instanceof IrWhen choice) {
                var inputs = forwardingInputs(call, forwarded);
                return isPureChoice(choice, guard -> isBooleanGuard(guard, inputs, call, symbol -> false),
                    branch -> selectsAuthoredCallbackOnEveryPath(branch, call, candidates, selected, forwarded));
            }

            // Each terminal branch may directly call one callback or forward
            // it through a proven helper. The other callback cannot enter its
            // arguments, including through a nested expression.
            class CallbackReferences extends IrVisitor<Unit, Void> {
                final Set<IrValueDeclaration> used = new HashSet<>();

                @Override public Unit visitElement(IrElement node, Void unused) {
                    if (used.size() < 2) node.acceptChildren(this, null);
                    return Unit.INSTANCE;
                }

                @Override public Unit visitGetValue(IrGetValue read, Void unused) {
                    var target = read.getSymbol().getOwner();
                    if (candidates.contains(target)) used.add(target);
                    return Unit.INSTANCE;
                }
            }
            var references = new CallbackReferences();
            value.accept(references, null);
            if (references.used.size() != 1) return false;
            var target = (IrValueParameter) references.used.iterator().next();
            var active = new HashSet<IrSimpleFunctionSymbol>();
            active.add(call.callee().getSymbol());
            if (!invokesBlockOnEveryPath(value, call, target, forwarded, active)) return false;
            selected.add(target);
            return true;
        }

        private static boolean eligibleScriptInlineBlock(IrValueParameter parameter) {
            return parameter.getKind() == IrParameterKind.Regular && !parameter.isNoinline();
        }

        private static boolean eligibleInlineBlock(IrValueParameter parameter) {
            return eligibleScriptInlineBlock(parameter) && !parameter.isCrossinline();
        }

        private boolean knownImmediateStdlibCallback(IrSimpleFunction callee) {
            var name = IrUtilsKt.getFqNameWhenAvailable(callee);
            if (name == null) return false;
            var parameters = callee.getParameters();
            boolean pair = parameters.size() == 2;
            boolean extension = pair && parameters.get(0).getKind() == IrParameterKind.ExtensionReceiver;
            return switch (name.asString()) {
                // These pinned stdlib implementations invoke their callback once.
                case "kotlin.run", "kotlin.runCatching" -> parameters.size() == 1 || extension;
                case "kotlin.let", "kotlin.also", "kotlin.apply", "kotlin.takeIf", "kotlin.takeUnless" -> extension;
                case "kotlin.with" -> pair && parameters.get(0).getKind() == IrParameterKind.Regular;
                // These Result extensions select a callback without moving or retaining it.
                case "kotlin.onSuccess", "kotlin.onFailure" -> extension &&
                    parameters.get(0).getType().equals(callee.getReturnType()) &&
                    new FqName("kotlin.Result").equals(IrTypesKt.getClassFqName(callee.getReturnType()));
                case "kotlin.collections.forEach", "kotlin.collections.forEachIndexed" ->
                    knownCollectionAction(callee);
                case "kotlin.collections.onEach", "kotlin.collections.onEachIndexed" ->
                    knownCollectionOnEach(callee);
                case "kotlin.sequences.forEach", "kotlin.sequences.forEachIndexed" -> knownSequenceAction(callee);
                case "kotlin.collections.map", "kotlin.collections.mapIndexed",
                     "kotlin.collections.filter", "kotlin.collections.filterIndexed", "kotlin.collections.filterNot",
                     "kotlin.collections.takeWhile", "kotlin.collections.dropWhile", "kotlin.collections.partition",
                     "kotlin.collections.any", "kotlin.collections.all", "kotlin.collections.none", "kotlin.collections.count",
                     "kotlin.collections.indexOfFirst", "kotlin.collections.indexOfLast",
                     "kotlin.collections.first", "kotlin.collections.last", "kotlin.collections.single",
                     "kotlin.collections.firstOrNull", "kotlin.collections.find",
                     "kotlin.collections.lastOrNull", "kotlin.collections.findLast",
                     "kotlin.collections.singleOrNull", "kotlin.collections.mapNotNull",
                     "kotlin.collections.mapIndexedNotNull", "kotlin.collections.firstNotNullOf",
                     "kotlin.collections.firstNotNullOfOrNull",
                     "kotlin.collections.zip", "kotlin.collections.zipWithNext",
                     "kotlin.collections.flatMap", "kotlin.collections.flatMapIndexed",
                     "kotlin.collections.flatMapTo", "kotlin.collections.flatMapIndexedTo",
                     "kotlin.sequences.flatMapTo", "kotlin.sequences.flatMapIndexedTo",
                     "kotlin.collections.mapTo", "kotlin.collections.mapIndexedTo",
                     "kotlin.collections.mapNotNullTo", "kotlin.collections.mapIndexedNotNullTo",
                     "kotlin.collections.filterTo", "kotlin.collections.filterNotTo",
                     "kotlin.collections.filterIndexedTo",
                     "kotlin.sequences.mapTo", "kotlin.sequences.mapIndexedTo",
                     "kotlin.sequences.mapNotNullTo", "kotlin.sequences.mapIndexedNotNullTo",
                     "kotlin.sequences.filterTo", "kotlin.sequences.filterNotTo",
                     "kotlin.sequences.filterIndexedTo",
                     "kotlin.sequences.firstNotNullOf", "kotlin.sequences.firstNotNullOfOrNull" -> knownEagerCollectionResult(callee);
                case "kotlin.sequences.first", "kotlin.sequences.firstOrNull", "kotlin.sequences.find",
                     "kotlin.sequences.last", "kotlin.sequences.lastOrNull", "kotlin.sequences.findLast",
                     "kotlin.sequences.single", "kotlin.sequences.singleOrNull", "kotlin.sequences.indexOfFirst",
                     "kotlin.sequences.indexOfLast", "kotlin.sequences.any", "kotlin.sequences.all",
                     "kotlin.sequences.none", "kotlin.sequences.count" -> knownSequenceTerminalPredicate(callee);
                // The pinned repeat loops over 0 until count and invokes action synchronously.
                // A scope snapshot is entered per invocation and also restored on nonlocal exit.
                case "kotlin.repeat" -> pair && parameters.get(0).getKind() == IrParameterKind.Regular &&
                    parameters.get(0).getType().equals(context.getIrBuiltIns().getIntType()) &&
                    callee.getReturnType().equals(context.getIrBuiltIns().getUnitType());
                default -> knownTextCallback(callee) || knownCollectionAccumulation(callee) || knownCollectionAssociation(callee) ||
                    knownGroupingCallbacks(callee, false) || knownResultCallbacks(callee, false) ||
                    knownFallbackCallbacks(callee) || knownExtremaCallbacks(callee);
            };
        }

        private IrType synchronousElement(IrSimpleType receiver, boolean reverseList) {
            var name = IrTypesKt.getClassFqName(receiver);
            if (name == null) return null;
            var types = context.getIrBuiltIns();
            return switch (name.asString()) {
                case "kotlin.Array", "kotlin.collections.Iterable", "kotlin.collections.List" ->
                    (reverseList || !name.asString().equals("kotlin.collections.List")) &&
                    receiver.getArguments().size() == 1 &&
                    receiver.getArguments().get(0) instanceof IrTypeProjection element ? element.getType() : null;
                case "kotlin.BooleanArray" -> types.getBooleanType();
                case "kotlin.ByteArray" -> types.getByteType();
                case "kotlin.CharArray" -> types.getCharType();
                case "kotlin.ShortArray" -> types.getShortType();
                case "kotlin.IntArray" -> types.getIntType();
                case "kotlin.LongArray" -> types.getLongType();
                case "kotlin.FloatArray" -> types.getFloatType();
                case "kotlin.DoubleArray" -> types.getDoubleType();
                default -> null;
            };
        }

        private boolean knownCollectionAction(IrSimpleFunction callee) {
            var name = IrUtilsKt.getFqNameWhenAvailable(callee);
            if (name == null) return false;
            boolean indexed = name.asString().equals("kotlin.collections.forEachIndexed");
            if (!indexed && !name.asString().equals("kotlin.collections.forEach")) return false;
            var parameters = callee.getParameters();
            var unit = context.getIrBuiltIns().getUnitType();
            if (IrUtilsKt.getFileOrNull(callee) != null || parameters.size() != 2 ||
                parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !eligibleInlineBlock(parameters.get(1)) || !unit.equals(callee.getReturnType()) ||
                !(parameters.get(0).getType() instanceof IrSimpleType receiver)) return false;
            var generics = callee.getTypeParameters();
            var action = parameters.get(1).getType();
            var element = synchronousElement(receiver, false);
            if (element != null) {
                if (generics.size() != receiver.getArguments().size() ||
                    (!generics.isEmpty() && !IrTypesKt.getDefaultType(generics.get(0)).equals(element))) return false;
                return indexed
                    ? hasTypeArguments(action, "kotlin.Function2", context.getIrBuiltIns().getIntType(), element, unit)
                    : hasTypeArguments(action, "kotlin.Function1", element, unit);
            }
            // The standard Map overload passes an original entry once per iteration.
            if (indexed || generics.size() != 2 || !(action instanceof IrSimpleType function) ||
                function.getArguments().size() != 2 ||
                !(function.getArguments().get(0) instanceof IrTypeProjection entry)) return false;
            var key = IrTypesKt.getDefaultType(generics.get(0));
            var value = IrTypesKt.getDefaultType(generics.get(1));
            return hasTypeArguments(receiver, "kotlin.collections.Map", key, value) &&
                hasTypeArguments(entry.getType(), "kotlin.collections.Map.Entry", key, value) &&
                hasTypeArguments(action, "kotlin.Function1", entry.getType(), unit);
        }

        private boolean knownCollectionOnEach(IrSimpleFunction callee) {
            var name = IrUtilsKt.getFqNameWhenAvailable(callee);
            if (name == null || IrUtilsKt.getFileOrNull(callee) != null) return false;
            boolean indexed = name.asString().equals("kotlin.collections.onEachIndexed");
            if (!indexed && !name.asString().equals("kotlin.collections.onEach")) return false;
            var parameters = callee.getParameters();
            if (parameters.size() != 2 || parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !eligibleInlineBlock(parameters.get(1)) ||
                !(parameters.get(0).getType() instanceof IrSimpleType receiver) ||
                !receiver.equals(callee.getReturnType())) return false;

            var types = context.getIrBuiltIns();
            var generics = callee.getTypeParameters();
            var action = parameters.get(1).getType();
            var element = synchronousElement(receiver, false);
            if (element != null) {
                var receiverClass = IrTypesKt.getClassFqName(receiver);
                if (receiverClass == null) return false;
                if (new FqName("kotlin.Array").equals(receiverClass)) {
                    if (generics.size() != 1 || !IrTypesKt.getDefaultType(generics.get(0)).equals(element)) return false;
                } else if (!generics.isEmpty()) return false;
            } else {
                if (generics.size() != 2 && (indexed || generics.size() != 3)) return false;
                var container = generics.get(generics.size() - 1);
                if (!IrTypesKt.getDefaultType(container).equals(receiver) || container.getSuperTypes().size() != 1) return false;
                var bound = container.getSuperTypes().get(0);
                var first = IrTypesKt.getDefaultType(generics.get(0));
                if (generics.size() == 2) {
                    if (!hasTypeArguments(bound, "kotlin.collections.Iterable", first)) return false;
                    element = first;
                } else {
                    var value = IrTypesKt.getDefaultType(generics.get(1));
                    if (!hasTypeArguments(bound, "kotlin.collections.Map", first, value) ||
                        !(action instanceof IrSimpleType function) || function.getArguments().size() != 2 ||
                        !(function.getArguments().get(0) instanceof IrTypeProjection entry) ||
                        !hasTypeArguments(entry.getType(), "kotlin.collections.Map.Entry", first, value)) return false;
                    element = entry.getType();
                }
            }
            // The pinned collection overloads execute eagerly and return the original receiver.
            // Sequence operations are not in this package or signature set.
            return indexed
                ? hasTypeArguments(action, "kotlin.Function2", types.getIntType(), element, types.getUnitType())
                : hasTypeArguments(action, "kotlin.Function1", element, types.getUnitType());
        }

        private boolean knownCollectionSelection(IrSimpleFunction callee, String name) {
            var parameters = callee.getParameters();
            if (!(parameters.get(0).getType() instanceof IrSimpleType receiver)) return false;
            boolean reverseList = switch (name) {
                case "kotlin.collections.last", "kotlin.collections.lastOrNull",
                     "kotlin.collections.findLast", "kotlin.collections.indexOfLast" -> true;
                default -> false;
            };
            var element = synchronousElement(receiver, reverseList);
            var generics = callee.getTypeParameters();
            if (element == null || generics.size() != receiver.getArguments().size() ||
                (!generics.isEmpty() && !IrTypesKt.getDefaultType(generics.get(0)).equals(element))) return false;
            // Each overload scans synchronously and preserves its own missing
            // element contract: an integer sentinel, a throw, or null.
            var result = switch (name) {
                case "kotlin.collections.indexOfFirst", "kotlin.collections.indexOfLast" -> context.getIrBuiltIns().getIntType();
                case "kotlin.collections.first", "kotlin.collections.last", "kotlin.collections.single" -> element;
                default -> IrTypesKt.makeNullable(element);
            };
            return hasTypeArguments(parameters.get(1).getType(), "kotlin.Function1", element,
                context.getIrBuiltIns().getBooleanType()) && result.equals(callee.getReturnType());
        }

        private boolean knownTextCallback(IrSimpleFunction callee) {
            var name = IrUtilsKt.getFqNameWhenAvailable(callee);
            if (name == null || name.isRoot() || !new FqName("kotlin.text").equals(name.parent()) ||
                IrUtilsKt.getFileOrNull(callee) != null) return false;
            var parameters = callee.getParameters();
            if (parameters.isEmpty() || parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver) return false;
            var operation = name.shortName().asString();
            switch (operation) {
                case "forEach", "forEachIndexed", "onEach", "onEachIndexed":
                    return knownTextAction(callee, operation);
                default:
                    break;
            }
            var receiver = parameters.get(0).getType();
            var types = context.getIrBuiltIns();
            var receiverName = IrTypesKt.getClassFqName(receiver);
            if (!receiver.equals(types.getStringType()) &&
                !(receiver instanceof IrSimpleType simple &&
                  simple.getNullability() != SimpleTypeNullability.MARKED_NULLABLE &&
                  new FqName("kotlin.CharSequence").equals(receiverName))) return false;

            if (!callee.getTypeParameters().isEmpty())
                return knownTextTransform(callee, operation);
            if (parameters.size() != 2 || !eligibleInlineBlock(parameters.get(1))) return false;

            // These pinned character predicates execute inline before the
            // original string, sentinel, scalar or paired result is returned.
            var character = types.getCharType();
            var flag = types.getBooleanType();
            var callback = parameters.get(1).getType();
            if (operation.equals("filterIndexed")
                ? !hasTypeArguments(callback, "kotlin.Function2", types.getIntType(), character, flag)
                : !hasTypeArguments(callback, "kotlin.Function1", character, flag)) return false;
            var result = callee.getReturnType();
            return switch (operation) {
                case "first", "last", "single" -> result.equals(character);
                case "firstOrNull", "find", "lastOrNull", "findLast", "singleOrNull" ->
                    result.equals(IrTypesKt.makeNullable(character));
                case "indexOfFirst", "indexOfLast", "count" -> result.equals(types.getIntType());
                case "any", "all", "none" -> result.equals(flag);
                case "filter", "filterIndexed", "filterNot", "takeWhile", "dropWhile", "takeLastWhile", "dropLastWhile" ->
                    result.equals(receiver);
                case "partition" -> hasTypeArguments(result, "kotlin.Pair", receiver, receiver);
                default -> false;
            };
        }

        private boolean knownTextAction(IrSimpleFunction callee, String operation) {
            var parameters = callee.getParameters();
            var generics = callee.getTypeParameters();
            if (parameters.size() != 2 || !eligibleInlineBlock(parameters.get(1))) return false;
            var types = context.getIrBuiltIns();
            var unit = types.getUnitType();
            var letter = types.getCharType();
            var block = parameters.get(1).getType();
            boolean indexed = operation.endsWith("Indexed");
            if (indexed ? !hasTypeArguments(block, "kotlin.Function2", types.getIntType(), letter, unit)
                        : !hasTypeArguments(block, "kotlin.Function1", letter, unit)) return false;

            var receiver = parameters.get(0).getType();
            if (operation.startsWith("forEach"))
                return generics.isEmpty() && hasTypeArguments(receiver, "kotlin.CharSequence") &&
                    unit.equals(callee.getReturnType());

            // Unlike Sequence.onEach, the text overload executes its action
            // immediately and returns the exact original CharSequence subtype.
            if (generics.size() != 1) return false;
            var source = generics.get(0);
            var sourceType = IrTypesKt.getDefaultType(source);
            return receiver.equals(sourceType) && callee.getReturnType().equals(sourceType) &&
                source.getSuperTypes().stream().anyMatch(bound -> hasTypeArguments(bound, "kotlin.CharSequence"));
        }

        private boolean knownTextTransform(IrSimpleFunction callee, String operation) {
            switch (operation) {
                case "map", "mapIndexed", "mapNotNull", "mapIndexedNotNull",
                     "mapTo", "mapIndexedTo", "mapNotNullTo", "mapIndexedNotNullTo":
                    break;
                default:
                    return false;
            }
            boolean destination = operation.endsWith("To");
            int callbackIndex = destination ? 2 : 1;
            var parameters = callee.getParameters();
            var generics = callee.getTypeParameters();
            if (parameters.size() != callbackIndex + 1 || generics.size() != (destination ? 2 : 1) ||
                !eligibleInlineBlock(parameters.get(callbackIndex))) return false;

            var value = IrTypesKt.getDefaultType(generics.get(0));
            var transformed = operation.contains("NotNull") ? IrTypesKt.makeNullable(value) : value;
            var callback = parameters.get(callbackIndex).getType();
            var types = context.getIrBuiltIns();
            boolean matchesCallback = operation.contains("Indexed")
                ? hasTypeArguments(callback, "kotlin.Function2", types.getIntType(), types.getCharType(), transformed)
                : hasTypeArguments(callback, "kotlin.Function1", types.getCharType(), transformed);
            // Keep the exact synchronous overload and, for writes, the
            // caller's original destination type and identity.
            return matchesCallback && (destination
                ? returnsCollectionDestination(callee, generics.get(1), value)
                : hasTypeArguments(callee.getReturnType(), "kotlin.collections.List", value));
        }

        private boolean knownSequenceAction(IrSimpleFunction callee) {
            var name = IrUtilsKt.getFqNameWhenAvailable(callee);
            if (name == null || IrUtilsKt.getFileOrNull(callee) != null) return false;
            boolean indexed;
            switch (name.asString()) {
                case "kotlin.sequences.forEach": indexed = false; break;
                case "kotlin.sequences.forEachIndexed": indexed = true; break;
                default: return false;
            }
            var parameters = callee.getParameters();
            var generics = callee.getTypeParameters();
            var types = context.getIrBuiltIns();
            var unit = types.getUnitType();
            if (parameters.size() != 2 || generics.size() != 1 ||
                parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !eligibleInlineBlock(parameters.get(1)) || !callee.getReturnType().equals(unit)) return false;

            // Sequence onEach retains a callback for later iteration. Only
            // these terminal actions consume theirs before returning.
            var item = IrTypesKt.getDefaultType(generics.get(0));
            var action = parameters.get(1).getType();
            return hasTypeArguments(parameters.get(0).getType(), "kotlin.sequences.Sequence", item) &&
                (indexed ? hasTypeArguments(action, "kotlin.Function2", types.getIntType(), item, unit)
                         : hasTypeArguments(action, "kotlin.Function1", item, unit));
        }

        private boolean knownSequenceTerminalPredicate(IrSimpleFunction callee) {
            var name = IrUtilsKt.getFqNameWhenAvailable(callee);
            if (name == null || name.isRoot() || !new FqName("kotlin.sequences").equals(name.parent())) return false;
            var parameters = callee.getParameters();
            var generics = callee.getTypeParameters();
            if (IrUtilsKt.getFileOrNull(callee) != null || parameters.size() != 2 || generics.size() != 1 ||
                parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !eligibleInlineBlock(parameters.get(1))) return false;
            var element = IrTypesKt.getDefaultType(generics.get(0));
            var types = context.getIrBuiltIns();
            // A terminal predicate is consumed before this call returns.
            // The lazy filter/map operators keep their existing exclusions.
            var result = switch (callee.getName().asString()) {
                case "first", "last", "single" -> element;
                case "firstOrNull", "find", "lastOrNull", "findLast", "singleOrNull" -> IrTypesKt.makeNullable(element);
                case "indexOfFirst", "indexOfLast", "count" -> types.getIntType();
                case "any", "all", "none" -> types.getBooleanType();
                default -> null;
            };
            return result != null && result.equals(callee.getReturnType()) &&
                hasTypeArguments(parameters.get(0).getType(), "kotlin.sequences.Sequence", element) &&
                hasTypeArguments(parameters.get(1).getType(), "kotlin.Function1", element, types.getBooleanType());
        }

        private boolean knownEagerCollectionResult(IrSimpleFunction callee) {
            var parameters = callee.getParameters();
            var name = IrUtilsKt.getFqNameWhenAvailable(callee);
            if (name == null || IrUtilsKt.getFileOrNull(callee) != null) return false;
            var qualifiedName = name.asString();
            if (qualifiedName.equals("kotlin.collections.zip") || qualifiedName.equals("kotlin.collections.zipWithNext"))
                return knownCollectionZip(callee, name.shortName().asString().equals("zipWithNext"));
            switch (qualifiedName) {
                case "kotlin.collections.flatMap", "kotlin.collections.flatMapIndexed",
                     "kotlin.collections.flatMapTo", "kotlin.collections.flatMapIndexedTo",
                     "kotlin.sequences.flatMapTo", "kotlin.sequences.flatMapIndexedTo":
                    return knownCollectionFlattening(callee, name.shortName().asString());
                case "kotlin.collections.mapTo", "kotlin.collections.mapIndexedTo",
                     "kotlin.collections.mapNotNullTo", "kotlin.collections.mapIndexedNotNullTo",
                     "kotlin.collections.filterTo", "kotlin.collections.filterNotTo",
                     "kotlin.collections.filterIndexedTo",
                     "kotlin.sequences.mapTo", "kotlin.sequences.mapIndexedTo",
                     "kotlin.sequences.mapNotNullTo", "kotlin.sequences.mapIndexedNotNullTo",
                     "kotlin.sequences.filterTo", "kotlin.sequences.filterNotTo",
                     "kotlin.sequences.filterIndexedTo":
                    return knownCollectionDestination(callee, name.shortName().asString(),
                        name.parent().asString().equals("kotlin.sequences"));
                default:
                    break;
            }
            if (parameters.size() != 2 || parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !eligibleInlineBlock(parameters.get(1))) return false;
            switch (qualifiedName) {
                case "kotlin.collections.indexOfFirst", "kotlin.collections.indexOfLast",
                     "kotlin.collections.first", "kotlin.collections.last", "kotlin.collections.single",
                     "kotlin.collections.firstOrNull", "kotlin.collections.find",
                     "kotlin.collections.lastOrNull", "kotlin.collections.findLast", "kotlin.collections.singleOrNull":
                    return knownCollectionSelection(callee, qualifiedName);
                default:
                    break;
            }
            boolean indexed = switch (qualifiedName) {
                case "kotlin.collections.mapIndexed", "kotlin.collections.filterIndexed",
                     "kotlin.collections.mapIndexedNotNull" -> true;
                default -> false;
            };
            var scalarResult = switch (qualifiedName) {
                case "kotlin.collections.any", "kotlin.collections.all", "kotlin.collections.none" ->
                    context.getIrBuiltIns().getBooleanType();
                case "kotlin.collections.count" -> context.getIrBuiltIns().getIntType();
                default -> null;
            };
            boolean scalarPredicate = scalarResult != null;
            boolean partitioned = qualifiedName.equals("kotlin.collections.partition");
            boolean predicate = scalarPredicate || partitioned || switch (qualifiedName) {
                case "kotlin.collections.filter", "kotlin.collections.filterIndexed", "kotlin.collections.filterNot",
                     "kotlin.collections.takeWhile", "kotlin.collections.dropWhile" -> true;
                default -> false;
            };
            boolean sequenceFirstNonNull = qualifiedName.equals("kotlin.sequences.firstNotNullOf") ||
                qualifiedName.equals("kotlin.sequences.firstNotNullOfOrNull");
            boolean firstNonNull = sequenceFirstNonNull || qualifiedName.equals("kotlin.collections.firstNotNullOf") ||
                qualifiedName.equals("kotlin.collections.firstNotNullOfOrNull");
            boolean nullableMapping = firstNonNull || qualifiedName.equals("kotlin.collections.mapNotNull") ||
                qualifiedName.equals("kotlin.collections.mapIndexedNotNull");
            boolean mapping = nullableMapping || qualifiedName.equals("kotlin.collections.map") ||
                qualifiedName.equals("kotlin.collections.mapIndexed");
            if (!predicate && !mapping) return false;
            if (!(parameters.get(0).getType() instanceof IrSimpleType receiver) ||
                !(parameters.get(1).getType() instanceof IrSimpleType block) ||
                !(callee.getReturnType() instanceof IrSimpleType result) ||
                !new FqName(indexed ? "kotlin.Function2" : "kotlin.Function1").equals(IrTypesKt.getClassFqName(block)) ||
                block.getArguments().size() != (indexed ? 3 : 2)) return false;
            if (indexed && (!(block.getArguments().get(0) instanceof IrTypeProjection position) ||
                !position.getType().equals(context.getIrBuiltIns().getIntType()))) return false;
            int elementIndex = indexed ? 1 : 0;
            if (!(block.getArguments().get(elementIndex) instanceof IrTypeProjection input) ||
                !(block.getArguments().get(elementIndex + 1) instanceof IrTypeProjection output)) return false;
            var booleanType = context.getIrBuiltIns().getBooleanType();
            if ((predicate && !output.getType().equals(booleanType)) ||
                (scalarPredicate && !result.equals(scalarResult))) return false;

            var generics = callee.getTypeParameters();
            var transformedType = output.getType();
            if (nullableMapping && (!(transformedType instanceof IrSimpleType transformed) ||
                generics.isEmpty() || transformed.getClassifier() != generics.get(generics.size() - 1).getSymbol() ||
                transformed.getNullability() != SimpleTypeNullability.MARKED_NULLABLE)) return false;
            var receiverClass = IrTypesKt.getClassFqName(receiver);
            var resultClass = IrTypesKt.getClassFqName(result);
            boolean matchesMappedResult = firstNonNull
                ? (qualifiedName.endsWith("OrNull") ? result.equals(transformedType) : nonNullResult(result, transformedType))
                : new FqName("kotlin.collections.List").equals(resultClass) &&
                    result.getArguments().size() == 1 &&
                    result.getArguments().get(0) instanceof IrTypeProjection resultElement &&
                    (nullableMapping ? nonNullResult(resultElement.getType(), transformedType) :
                        resultElement.getType().equals(predicate ? input.getType() : transformedType));
            if (sequenceFirstNonNull)
                return generics.size() == 2 &&
                    hasTypeArguments(receiver, "kotlin.sequences.Sequence", IrTypesKt.getDefaultType(generics.get(0))) &&
                    IrTypesKt.getDefaultType(generics.get(0)).equals(input.getType()) && matchesMappedResult;

            // Iterable and the pinned JVM/Native array extensions consume the
            // callback synchronously. Other Sequence and user overloads are excluded.
            var element = synchronousElement(receiver, false);
            if (element != null) {
                int receiverParameters = receiver.getArguments().size();
                if (!element.equals(input.getType()) || generics.size() != receiverParameters + (mapping ? 1 : 0) ||
                    (receiverParameters == 1 && !IrTypesKt.getDefaultType(generics.get(0)).equals(element))) return false;
                if (mapping && !nullableMapping &&
                    !IrTypesKt.getDefaultType(generics.get(receiverParameters)).equals(transformedType)) return false;
                // The pinned partition executes the predicate exactly once per element
                // and returns both lists with the original element type.
                if (partitioned)
                    return new FqName("kotlin.Pair").equals(resultClass) && result.getArguments().size() == 2 &&
                        result.getArguments().get(0) instanceof IrTypeProjection accepted &&
                        hasTypeArguments(accepted.getType(), "kotlin.collections.List", element) &&
                        hasTypeArguments(result, "kotlin.Pair", accepted.getType(), accepted.getType());
                return scalarPredicate || matchesMappedResult;
            }

            // Only the audited Map overloads synchronously pass each original entry.
            boolean mapPredicate = scalarPredicate || qualifiedName.equals("kotlin.collections.filter") ||
                qualifiedName.equals("kotlin.collections.filterNot");
            if (indexed || (!mapping && !mapPredicate) || !new FqName("kotlin.collections.Map").equals(receiverClass) ||
                receiver.getArguments().size() != 2 || !(input.getType() instanceof IrSimpleType entryType) ||
                entryType.getArguments().size() != 2 ||
                !new FqName("kotlin.collections.Map.Entry").equals(IrTypesKt.getClassFqName(entryType))) return false;
            if (mapPredicate) {
                if (generics.size() != 2 || (!scalarPredicate &&
                    (!new FqName("kotlin.collections.Map").equals(resultClass) || result.getArguments().size() != 2))) return false;
            } else if (generics.size() != 3 || !matchesMappedResult ||
                !(transformedType instanceof IrSimpleType mappedType) ||
                mappedType.getClassifier() != generics.get(2).getSymbol()) return false;
            for (int index = 0; index < 2; index++) {
                if (!(receiver.getArguments().get(index) instanceof IrTypeProjection argument) ||
                    !(entryType.getArguments().get(index) instanceof IrTypeProjection entryArgument) ||
                    !(argument.getType() instanceof IrSimpleType argumentType) ||
                    argumentType.getClassifier() != generics.get(index).getSymbol() ||
                    !argument.getType().equals(entryArgument.getType())) return false;
                if (mapPredicate && !scalarPredicate && (!(result.getArguments().get(index) instanceof IrTypeProjection resultArgument) ||
                    !argument.getType().equals(resultArgument.getType()))) return false;
            }
            return true;
        }

        private boolean knownCollectionDestination(IrSimpleFunction callee, String name, boolean sequence) {
            var parameters = callee.getParameters();
            if (parameters.size() != 3 || parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !eligibleInlineBlock(parameters.get(2)) ||
                !(parameters.get(0).getType() instanceof IrSimpleType receiver)) return false;
            var generics = callee.getTypeParameters();
            IrType element;
            if (sequence) {
                if (generics.isEmpty()) return false;
                element = IrTypesKt.getDefaultType(generics.get(0));
                if (!hasTypeArguments(receiver, "kotlin.sequences.Sequence", element)) return false;
            } else {
                element = synchronousElement(receiver, false);
                if (element == null) return false;
            }
            int receiverTypes = receiver.getArguments().size();
            boolean mapping = name.startsWith("map");
            int destinationIndex = receiverTypes + (mapping ? 1 : 0);
            if (generics.size() != destinationIndex + 1 ||
                (receiverTypes != 0 && !element.equals(IrTypesKt.getDefaultType(generics.get(0))))) return false;
            var value = mapping ? IrTypesKt.getDefaultType(generics.get(receiverTypes)) : element;
            if (!returnsCollectionDestination(callee, generics.get(destinationIndex), value)) return false;
            var result = mapping
                ? (name.endsWith("NotNullTo") ? IrTypesKt.makeNullable(value) : value)
                : context.getIrBuiltIns().getBooleanType();
            var callback = parameters.get(2).getType();
            return name.contains("Indexed")
                ? hasTypeArguments(callback, "kotlin.Function2", context.getIrBuiltIns().getIntType(), element, result)
                : hasTypeArguments(callback, "kotlin.Function1", element, result);
        }

        private static boolean returnsCollectionDestination(IrSimpleFunction callee, IrTypeParameter destination,
                                                            IrType element) {
            var type = IrTypesKt.getDefaultType(destination);
            var parameter = callee.getParameters().get(1);
            return parameter.getKind() == IrParameterKind.Regular && parameter.getType().equals(type) &&
                callee.getReturnType().equals(type) && destination.getSuperTypes().stream()
                    .anyMatch(bound -> hasTypeArguments(bound, "kotlin.collections.MutableCollection", element));
        }

        private boolean knownCollectionFlattening(IrSimpleFunction callee, String name) {
            boolean indexed = name.contains("Indexed");
            boolean destination = name.endsWith("To");
            int callbackIndex = destination ? 2 : 1;
            var parameters = callee.getParameters();
            var generics = callee.getTypeParameters();
            if (parameters.size() != callbackIndex + 1 ||
                parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !(parameters.get(0).getType() instanceof IrSimpleType receiver) ||
                !eligibleInlineBlock(parameters.get(callbackIndex)) ||
                !(parameters.get(callbackIndex).getType() instanceof IrSimpleType callback)) return false;
            int receiverTypes = receiver.getArguments().size();
            if (generics.size() != receiverTypes + (destination ? 2 : 1)) return false;
            var resultElement = IrTypesKt.getDefaultType(generics.get(receiverTypes));
            int inputIndex = indexed ? 1 : 0;
            if (callback.getArguments().size() != inputIndex + 2 ||
                !(callback.getArguments().get(inputIndex) instanceof IrTypeProjection input) ||
                !(callback.getArguments().get(inputIndex + 1) instanceof IrTypeProjection output)) return false;

            var element = synchronousElement(receiver, false);
            var receiverName = IrTypesKt.getClassFqName(receiver);
            if (new FqName("kotlin.collections.Map").equals(receiverName)) {
                if (indexed || receiverTypes != 2) return false;
                var key = IrTypesKt.getDefaultType(generics.get(0));
                var value = IrTypesKt.getDefaultType(generics.get(1));
                if (!hasTypeArguments(receiver, "kotlin.collections.Map", key, value) ||
                    !hasTypeArguments(input.getType(), "kotlin.collections.Map.Entry", key, value)) return false;
                element = input.getType();
            } else {
                // Sequence.flatMap/flatMapIndexed are deferred. Their pinned To
                // overloads consume the source and selector output before returning.
                if (destination && receiverTypes == 1 &&
                    hasTypeArguments(receiver, "kotlin.sequences.Sequence", IrTypesKt.getDefaultType(generics.get(0))))
                    element = IrTypesKt.getDefaultType(generics.get(0));
                if (element == null || (receiverTypes != 0 &&
                    (receiverTypes != 1 || !element.equals(IrTypesKt.getDefaultType(generics.get(0)))))) return false;
            }
            var selected = output.getType();
            if (!hasTypeArguments(selected, "kotlin.collections.Iterable", resultElement) &&
                !hasTypeArguments(selected, "kotlin.sequences.Sequence", resultElement)) return false;
            boolean matchesCallback = indexed
                ? hasTypeArguments(callback, "kotlin.Function2", context.getIrBuiltIns().getIntType(), element, selected)
                : hasTypeArguments(callback, "kotlin.Function1", element, selected);
            return matchesCallback && (destination
                ? returnsCollectionDestination(callee, generics.get(receiverTypes + 1), resultElement)
                : hasTypeArguments(callee.getReturnType(), "kotlin.collections.List", resultElement));
        }

        private boolean knownCollectionZip(IrSimpleFunction callee, boolean adjacent) {
            var parameters = callee.getParameters();
            int callbackPosition = adjacent ? 1 : 2;
            if (parameters.size() != callbackPosition + 1 ||
                parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !eligibleInlineBlock(parameters.get(callbackPosition)) ||
                !(parameters.get(0).getType() instanceof IrSimpleType receiver)) return false;
            var receiverClass = IrTypesKt.getClassFqName(receiver);
            var iterableClass = new FqName("kotlin.collections.Iterable");
            var left = synchronousElement(receiver, false);
            if (left == null) return false;
            var generics = callee.getTypeParameters();
            int declaredInputs = receiver.getArguments().size();
            if (declaredInputs != 0 && (generics.isEmpty() ||
                !left.equals(IrTypesKt.getDefaultType(generics.get(0))))) return false;

            // Only the eager stdlib variants take adjacent values or a paired
            // Iterable/array input. The matched functions call the transform
            // synchronously in order, including when the input lengths differ.
            var right = left;
            if (adjacent) {
                if (!iterableClass.equals(receiverClass)) return false;
            } else {
                var otherParameter = parameters.get(1);
                if (otherParameter.getKind() != IrParameterKind.Regular ||
                    !(otherParameter.getType() instanceof IrSimpleType other)) return false;
                var otherClass = IrTypesKt.getClassFqName(other);
                right = synchronousElement(other, false);
                if (right == null || (iterableClass.equals(receiverClass) && !iterableClass.equals(otherClass)))
                    return false;
                if (!other.getArguments().isEmpty()) {
                    if (generics.size() <= declaredInputs ||
                        !right.equals(IrTypesKt.getDefaultType(generics.get(declaredInputs)))) return false;
                    declaredInputs++;
                } else if (!receiverClass.equals(otherClass)) return false;
            }
            if (generics.size() != declaredInputs + 1) return false;
            var output = IrTypesKt.getDefaultType(generics.get(declaredInputs));
            return hasTypeArguments(parameters.get(callbackPosition).getType(), "kotlin.Function2", left, right, output) &&
                hasTypeArguments(callee.getReturnType(), "kotlin.collections.List", output);
        }

        private static boolean nonNullResult(IrType type, IrType transformedType) {
            return type instanceof IrSimpleType simple &&
                simple.getNullability() != SimpleTypeNullability.MARKED_NULLABLE &&
                IrTypesKt.makeNullable(type).equals(transformedType);
        }

        private boolean knownCollectionAssociation(IrSimpleFunction callee) {
            var name = IrUtilsKt.getFqNameWhenAvailable(callee);
            if (name == null || name.isRoot() || IrUtilsKt.getFileOrNull(callee) != null) return false;
            var namespace = name.parent().asString();
            if (namespace.equals("kotlin.text"))
                return knownTextAssociation(callee, name.shortName().asString(), false);
            boolean sequence = namespace.equals("kotlin.sequences");
            if (!sequence && !namespace.equals("kotlin.collections")) return false;
            var operation = name.shortName().asString();
            boolean destination = operation.endsWith("To");
            if (destination) operation = operation.substring(0, operation.length() - 2);
            boolean mapInput = operation.equals("mapKeys") || operation.equals("mapValues");
            if (destination && mapInput) return false;
            if (!mapInput && !Set.of("associate", "associateBy", "associateWith", "groupBy").contains(operation))
                return false;
            var parameters = callee.getParameters();
            var generics = callee.getTypeParameters();
            int callbackIndex = destination ? 2 : 1;
            int typeCount = mapInput || operation.equals("associate") ? 3 : 2;
            if (parameters.size() != callbackIndex + 1 ||
                parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !eligibleInlineBlock(parameters.get(callbackIndex)) ||
                generics.size() != typeCount + (destination ? 1 : 0)) return false;
            var receiver = parameters.get(0).getType();
            if (!(parameters.get(callbackIndex).getType() instanceof IrSimpleType callback) ||
                !new FqName("kotlin.Function1").equals(IrTypesKt.getClassFqName(callback)) ||
                callback.getArguments().size() != 2 ||
                !(callback.getArguments().get(0) instanceof IrTypeProjection input) ||
                !(callback.getArguments().get(1) instanceof IrTypeProjection output)) return false;
            var first = IrTypesKt.getDefaultType(generics.get(0));
            var second = IrTypesKt.getDefaultType(generics.get(1));
            var third = typeCount == 3 ? IrTypesKt.getDefaultType(generics.get(2)) : null;
            var result = callee.getReturnType();
            // These stdlib operations invoke each selector synchronously while
            // building the map. Match the receiver, callback and result together.
            if (mapInput) {
                return !sequence && hasTypeArguments(receiver, "kotlin.collections.Map", first, second) &&
                    hasTypeArguments(input.getType(), "kotlin.collections.Map.Entry", first, second) &&
                    third.equals(output.getType()) &&
                    (operation.equals("mapKeys")
                        ? hasTypeArguments(result, "kotlin.collections.Map", third, second)
                        : hasTypeArguments(result, "kotlin.collections.Map", first, third));
            }
            if (!hasTypeArguments(receiver, sequence ? "kotlin.sequences.Sequence" : "kotlin.collections.Iterable", first) ||
                !first.equals(input.getType())) return false;
            var mapped = output.getType();
            if (operation.equals("associate") ? !hasTypeArguments(mapped, "kotlin.Pair", second, third)
                : !second.equals(mapped)) return false;
            // In associateWith, the declaration order is <K, V>.
            var key = operation.equals("associateWith") ? first : second;
            var value = switch (operation) {
                case "associate" -> third;
                case "associateWith" -> second;
                default -> first;
            };
            return isAssociationResult(callee, destination ? generics.get(typeCount) : null,
                key, value, operation.equals("groupBy"));
        }

        private boolean knownPairedCallbacks(IrSimpleFunction callee) {
            if (knownGroupingCallbacks(callee, true) || knownResultCallbacks(callee, true)) return true;
            var name = IrUtilsKt.getFqNameWhenAvailable(callee);
            if (name == null || name.isRoot() || IrUtilsKt.getFileOrNull(callee) != null) return false;
            var namespace = name.parent().asString();
            if (namespace.equals("kotlin.text"))
                return knownTextAssociation(callee, name.shortName().asString(), true);
            boolean sequence = namespace.equals("kotlin.sequences");
            if (!sequence && !namespace.equals("kotlin.collections")) return false;
            var operation = name.shortName().asString();
            boolean destination = operation.endsWith("To");
            if (destination) operation = operation.substring(0, operation.length() - 2);
            boolean grouped = operation.equals("groupBy");
            if (!grouped && !operation.equals("associateBy")) return false;
            var parameters = callee.getParameters();
            var generics = callee.getTypeParameters();
            int callbackIndex = destination ? 2 : 1;
            if (parameters.size() != callbackIndex + 2 || generics.size() != (destination ? 4 : 3) ||
                parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !eligibleInlineBlock(parameters.get(callbackIndex)) ||
                !eligibleInlineBlock(parameters.get(callbackIndex + 1))) return false;
            var item = IrTypesKt.getDefaultType(generics.get(0));
            var key = IrTypesKt.getDefaultType(generics.get(1));
            var value = IrTypesKt.getDefaultType(generics.get(2));
            // The pinned implementations call keySelector then valueTransform for
            // each element before inserting into the map or the selected group.
            var source = sequence ? "kotlin.sequences.Sequence" : "kotlin.collections.Iterable";
            if (!hasTypeArguments(parameters.get(0).getType(), source, item) ||
                !hasTypeArguments(parameters.get(callbackIndex).getType(), "kotlin.Function1", item, key) ||
                !hasTypeArguments(parameters.get(callbackIndex + 1).getType(), "kotlin.Function1", item, value)) return false;
            return isAssociationResult(callee, destination ? generics.get(3) : null, key, value, grouped);
        }

        private boolean knownTextAssociation(IrSimpleFunction callee, String name, boolean paired) {
            boolean destination = name.endsWith("To");
            var operation = destination ? name.substring(0, name.length() - 2) : name;
            boolean pairTransform = operation.equals("associate");
            boolean grouped = operation.equals("groupBy");
            if (!grouped && !operation.equals("associateBy") && (paired || !pairTransform)) return false;

            var parameters = callee.getParameters();
            var generics = callee.getTypeParameters();
            int callbackIndex = destination ? 2 : 1;
            int valueTypes = paired || pairTransform ? 2 : 1;
            if (parameters.size() != callbackIndex + (paired ? 2 : 1) ||
                generics.size() != valueTypes + (destination ? 1 : 0) ||
                parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !eligibleInlineBlock(parameters.get(callbackIndex))) return false;

            // In the pinned text overloads the source is CharSequence rather
            // than generic Iterable<T>; the element is always the original Char.
            var source = parameters.get(0).getType();
            if (!(source instanceof IrSimpleType sequence) ||
                sequence.getNullability() == SimpleTypeNullability.MARKED_NULLABLE ||
                !hasTypeArguments(source, "kotlin.CharSequence")) return false;
            var letter = context.getIrBuiltIns().getCharType();
            var key = IrTypesKt.getDefaultType(generics.get(0));
            var value = valueTypes == 2 ? IrTypesKt.getDefaultType(generics.get(1)) : letter;
            var selector = parameters.get(callbackIndex).getType();
            if (pairTransform) {
                if (!(selector instanceof IrSimpleType function) || function.getArguments().size() != 2 ||
                    !(function.getArguments().get(1) instanceof IrTypeProjection pair) ||
                    !hasTypeArguments(selector, "kotlin.Function1", letter, pair.getType()) ||
                    !hasTypeArguments(pair.getType(), "kotlin.Pair", key, value)) return false;
            } else if (!hasTypeArguments(selector, "kotlin.Function1", letter, key)) {
                return false;
            }
            if (paired && (!eligibleInlineBlock(parameters.get(callbackIndex + 1)) ||
                !hasTypeArguments(parameters.get(callbackIndex + 1).getType(), "kotlin.Function1", letter, value))) return false;
            return isAssociationResult(callee, destination ? generics.get(valueTypes) : null, key, value, grouped);
        }

        private static boolean isAssociationResult(IrSimpleFunction callee, IrTypeParameter destination,
                                                   IrType key, IrType value, boolean grouped) {
            var result = callee.getReturnType();
            if (destination == null)
                return hasAssociationMap(result, key, value, grouped, false);
            var type = IrTypesKt.getDefaultType(destination);
            var parameter = callee.getParameters().get(1);
            return parameter.getKind() == IrParameterKind.Regular && parameter.getType().equals(type) &&
                result.equals(type) && destination.getSuperTypes().stream()
                    .anyMatch(bound -> hasAssociationMap(bound, key, value, grouped, true));
        }

        private static boolean hasAssociationMap(IrType result, IrType key, IrType value,
                                                 boolean grouped, boolean mutable) {
            var map = mutable ? "kotlin.collections.MutableMap" : "kotlin.collections.Map";
            if (!grouped) return hasTypeArguments(result, map, key, value);
            return result instanceof IrSimpleType group &&
                new FqName(map).equals(IrTypesKt.getClassFqName(group)) &&
                group.getArguments().size() == 2 &&
                group.getArguments().get(0) instanceof IrTypeProjection keyArgument && key.equals(keyArgument.getType()) &&
                group.getArguments().get(1) instanceof IrTypeProjection values &&
                hasTypeArguments(values.getType(),
                    mutable ? "kotlin.collections.MutableList" : "kotlin.collections.List", value);
        }

        private static boolean hasTypeArguments(IrType type, String qualifiedName, IrType... expected) {
            if (!(type instanceof IrSimpleType simple) ||
                !new FqName(qualifiedName).equals(IrTypesKt.getClassFqName(simple)) ||
                simple.getArguments().size() != expected.length) return false;
            for (int index = 0; index < expected.length; index++) {
                if (!(simple.getArguments().get(index) instanceof IrTypeProjection argument) ||
                    !expected[index].equals(argument.getType())) return false;
            }
            return true;
        }

        private boolean knownExtremaCallbacks(IrSimpleFunction callee) {
            var name = IrUtilsKt.getFqNameWhenAvailable(callee);
            if (name == null || IrUtilsKt.getFileOrNull(callee) != null) return false;
            var operation = name.shortName().asString();
            boolean returnsElement = switch (operation) {
                case "minBy", "maxBy", "minByOrNull", "maxByOrNull" -> true;
                default -> false;
            };
            if (!returnsElement && !Set.of("minOf", "maxOf", "minOfOrNull", "maxOfOrNull").contains(operation))
                return false;

            var parameters = callee.getParameters();
            var generics = callee.getTypeParameters();
            if (parameters.size() != 2 || parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !eligibleInlineBlock(parameters.get(1)) ||
                !(parameters.get(0).getType() instanceof IrSimpleType receiver) ||
                !(parameters.get(1).getType() instanceof IrSimpleType selector) ||
                !new FqName("kotlin.Function1").equals(IrTypesKt.getClassFqName(selector)) ||
                selector.getArguments().size() != 2 ||
                !(selector.getArguments().get(0) instanceof IrTypeProjection input) ||
                !(selector.getArguments().get(1) instanceof IrTypeProjection output)) return false;

            int inputParameters = receiver.getArguments().size();
            if (generics.size() < inputParameters || generics.size() > inputParameters + 1) return false;
            var element = input.getType();
            var key = output.getType();
            var packageName = name.parent().asString();
            if (packageName.equals("kotlin.sequences")) {
                if (inputParameters != 1 || !element.equals(IrTypesKt.getDefaultType(generics.get(0))) ||
                    !hasTypeArguments(receiver, "kotlin.sequences.Sequence", element)) return false;
            } else if (packageName.equals("kotlin.text")) {
                if (inputParameters != 0 || !hasTypeArguments(receiver, "kotlin.CharSequence") ||
                    receiver.getNullability() == SimpleTypeNullability.MARKED_NULLABLE ||
                    !element.equals(context.getIrBuiltIns().getCharType())) return false;
            } else if (packageName.equals("kotlin.collections") && inputParameters == 2) {
                var mapKey = IrTypesKt.getDefaultType(generics.get(0));
                var mapValue = IrTypesKt.getDefaultType(generics.get(1));
                if (!hasTypeArguments(receiver, "kotlin.collections.Map", mapKey, mapValue) ||
                    !hasTypeArguments(element, "kotlin.collections.Map.Entry", mapKey, mapValue)) return false;
            } else if (!packageName.equals("kotlin.collections") ||
                       !element.equals(synchronousElement(receiver, false)) ||
                       inputParameters == 1 && !element.equals(IrTypesKt.getDefaultType(generics.get(0)))) {
                return false;
            }

            if (generics.size() == inputParameters + 1) {
                var selectorType = generics.get(inputParameters);
                if (!key.equals(IrTypesKt.getDefaultType(selectorType)) ||
                    selectorType.getSuperTypes().stream().noneMatch(bound ->
                        hasTypeArguments(bound, "kotlin.Comparable", key))) return false;
            } else {
                var types = context.getIrBuiltIns();
                if (returnsElement || !key.equals(types.getFloatType()) && !key.equals(types.getDoubleType()))
                    return false;
            }

            // These terminal operations run selectors inline, in iteration
            // order. Some By overloads never evaluate the singleton's selector.
            var result = returnsElement ? element : key;
            if (operation.endsWith("OrNull")) result = IrTypesKt.makeNullable(result);
            return result.equals(callee.getReturnType());
        }

        private boolean knownFallbackCallbacks(IrSimpleFunction callee) {
            var name = IrUtilsKt.getFqNameWhenAvailable(callee);
            if (name == null || IrUtilsKt.getFileOrNull(callee) != null) return false;
            var parameters = callee.getParameters();
            var generics = callee.getTypeParameters();
            if (parameters.size() < 2 || parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !eligibleInlineBlock(parameters.get(parameters.size() - 1))) return false;

            var receiver = parameters.get(0).getType();
            var result = callee.getReturnType();
            var fallback = parameters.get(parameters.size() - 1).getType();
            switch (name.asString()) {
                case "kotlin.collections.ifEmpty", "kotlin.text.ifEmpty", "kotlin.text.ifBlank" -> {
                    if (parameters.size() != 2 || generics.size() != 2 ||
                        !IrTypesKt.getDefaultType(generics.get(0)).equals(receiver) ||
                        !IrTypesKt.getDefaultType(generics.get(1)).equals(result)) return false;
                    var bounds = generics.get(0).getSuperTypes();
                    if (!bounds.contains(result)) return false;
                    var allowed = name.parent().asString().equals("kotlin.text")
                        ? Set.of(new FqName("kotlin.CharSequence"))
                        : Set.of(new FqName("kotlin.Array"), new FqName("kotlin.collections.Collection"),
                                 new FqName("kotlin.collections.Map"));
                    return bounds.stream().map(IrTypesKt::getClassFqName)
                        .anyMatch(bound -> bound != null && allowed.contains(bound)) &&
                        hasTypeArguments(fallback, "kotlin.Function0", result);
                }
                case "kotlin.collections.getOrElse", "kotlin.collections.getOrPut", "kotlin.text.getOrElse" -> {
                    if (parameters.size() != 3 || parameters.get(1).getKind() != IrParameterKind.Regular) return false;
                    var keyOrIndex = parameters.get(1).getType();
                    if (generics.size() == 2) {
                        var key = IrTypesKt.getDefaultType(generics.get(0));
                        var value = IrTypesKt.getDefaultType(generics.get(1));
                        var map = name.shortName().asString().equals("getOrPut")
                            ? "kotlin.collections.MutableMap" : "kotlin.collections.Map";
                        return name.parent().asString().equals("kotlin.collections") &&
                            hasTypeArguments(receiver, map, key, value) && key.equals(keyOrIndex) &&
                            value.equals(result) && hasTypeArguments(fallback, "kotlin.Function0", value);
                    }
                    var types = context.getIrBuiltIns();
                    if (name.shortName().asString().equals("getOrPut") ||
                        !types.getIntType().equals(keyOrIndex) || !(receiver instanceof IrSimpleType simple)) return false;
                    var element = new FqName("kotlin.CharSequence").equals(IrTypesKt.getClassFqName(receiver))
                        ? types.getCharType() : synchronousElement(simple, true);
                    return element != null && generics.size() == simple.getArguments().size() &&
                        (generics.isEmpty() || IrTypesKt.getDefaultType(generics.get(0)).equals(element)) &&
                        element.equals(result) && hasTypeArguments(fallback, "kotlin.Function1", keyOrIndex, element);
                }
                default -> { return false; }
            }
        }

        private boolean knownResultCallbacks(IrSimpleFunction callee, boolean paired) {
            var name = IrUtilsKt.getFqNameWhenAvailable(callee);
            if (name == null || !name.parent().asString().equals("kotlin") ||
                IrUtilsKt.getFileOrNull(callee) != null) return false;
            var operation = name.shortName().asString();
            boolean fold = operation.equals("fold");
            boolean mapsValue = operation.equals("map") || operation.equals("mapCatching");
            boolean fallback = operation.equals("getOrElse");
            boolean recovers = operation.equals("recover") || operation.equals("recoverCatching");
            if (fold != paired || !(fold || mapsValue || fallback || recovers)) return false;

            var parameters = callee.getParameters();
            var generics = callee.getTypeParameters();
            int last = fold ? 2 : 1;
            if (parameters.size() != last + 1 || generics.size() != 2 ||
                parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !eligibleInlineBlock(parameters.get(last))) return false;

            // The pinned methods declare <R, T>, bounded by T : R for
            // methods that can return the original success value.
            var output = IrTypesKt.getDefaultType(generics.get(0));
            var input = IrTypesKt.getDefaultType(generics.get(1));
            if (!hasTypeArguments(parameters.get(0).getType(), "kotlin.Result", input) ||
                (fallback || recovers) && !generics.get(1).getSuperTypes().contains(output)) return false;
            if (fold && (!eligibleInlineBlock(parameters.get(1)) ||
                !hasTypeArguments(parameters.get(1).getType(), "kotlin.Function1", input, output))) return false;

            // Fold selects exactly one callback. The other methods invoke
            // at most one transform, without moving any exception boundary.
            var argument = mapsValue ? input : context.getIrBuiltIns().getThrowableType();
            return hasTypeArguments(parameters.get(last).getType(), "kotlin.Function1", argument, output) &&
                (fold || fallback ? callee.getReturnType().equals(output)
                    : hasTypeArguments(callee.getReturnType(), "kotlin.Result", output));
        }

        private boolean knownGroupingCallbacks(IrSimpleFunction callee, boolean paired) {
            var name = IrUtilsKt.getFqNameWhenAvailable(callee);
            if (name == null || !name.parent().asString().equals("kotlin.collections") ||
                IrUtilsKt.getFileOrNull(callee) != null) return false;
            var operation = name.shortName().asString();
            boolean aggregate = operation.equals("aggregate") || operation.equals("aggregateTo");
            boolean fold = operation.equals("fold") || operation.equals("foldTo");
            boolean reduce = operation.equals("reduce") || operation.equals("reduceTo");
            if (!(aggregate || fold || reduce) || paired && !fold) return false;
            boolean destination = operation.endsWith("To");
            int callbackIndex = (destination ? 2 : 1) + (fold ? 1 : 0);
            var parameters = callee.getParameters();
            var generics = callee.getTypeParameters();
            if (parameters.size() != callbackIndex + 1 || generics.size() != (destination ? 4 : 3) ||
                parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !eligibleInlineBlock(parameters.get(callbackIndex))) return false;

            // Reduce declares <S, T : S, K>; aggregate and fold declare <T, K, R>.
            var item = IrTypesKt.getDefaultType(generics.get(reduce ? 1 : 0));
            var key = IrTypesKt.getDefaultType(generics.get(reduce ? 2 : 1));
            var result = IrTypesKt.getDefaultType(generics.get(reduce ? 0 : 2));
            if (!hasTypeArguments(parameters.get(0).getType(), "kotlin.collections.Grouping", item, key) ||
                reduce && !generics.get(1).getSuperTypes().contains(result)) return false;
            if (destination) {
                var map = generics.get(3);
                var mapType = IrTypesKt.getDefaultType(map);
                var output = parameters.get(1);
                if (output.getKind() != IrParameterKind.Regular || !output.getType().equals(mapType) ||
                    !callee.getReturnType().equals(mapType) || map.getSuperTypes().stream()
                        .noneMatch(bound -> hasTypeArguments(bound, "kotlin.collections.MutableMap", key, result)))
                    return false;
            } else if (!hasTypeArguments(callee.getReturnType(), "kotlin.collections.Map", key, result)) {
                return false;
            }
            if (fold) {
                var initial = parameters.get(callbackIndex - 1);
                if (paired) {
                    if (!eligibleInlineBlock(initial) ||
                        !hasTypeArguments(initial.getType(), "kotlin.Function2", key, item, result)) return false;
                } else if (initial.getKind() != IrParameterKind.Regular || !initial.getType().equals(result)) {
                    return false;
                }
            }

            // The pinned terminal calls consume the Grouping immediately. The
            // key selector passed earlier to groupingBy is a different, retained callback.
            var callback = parameters.get(callbackIndex).getType();
            if (aggregate)
                return hasTypeArguments(callback, "kotlin.Function4", key, IrTypesKt.makeNullable(result), item,
                    context.getIrBuiltIns().getBooleanType(), result);
            if (fold && !paired) return hasTypeArguments(callback, "kotlin.Function2", result, item, result);
            return hasTypeArguments(callback, "kotlin.Function3", key, result, item, result);
        }

        private boolean knownCollectionAccumulation(IrSimpleFunction callee) {
            var name = IrUtilsKt.getFqNameWhenAvailable(callee);
            if (name == null || name.isRoot() || IrUtilsKt.getFileOrNull(callee) != null) return false;
            var namespace = name.parent().asString();
            boolean sequence = namespace.equals("kotlin.sequences");
            boolean text = namespace.equals("kotlin.text");
            if (!sequence && !text && !namespace.equals("kotlin.collections")) return false;
            var operation = name.shortName().asString();
            // Sequence accumulation is immediate only for these terminals.
            // runningFold/runningReduce/scan retain work for later iteration.
            if (sequence && switch (operation) {
                case "fold", "foldIndexed", "reduce", "reduceIndexed", "reduceOrNull", "reduceIndexedOrNull" -> false;
                default -> true;
            }) return false;
            boolean seeded = switch (operation) {
                case "fold", "foldIndexed", "foldRight", "foldRightIndexed",
                     "runningFold", "runningFoldIndexed", "scan", "scanIndexed" -> true;
                default -> false;
            };
            boolean reduced = switch (operation) {
                case "reduce", "reduceIndexed", "reduceRight", "reduceRightIndexed", "reduceOrNull",
                     "reduceIndexedOrNull", "reduceRightOrNull", "reduceRightIndexedOrNull",
                     "runningReduce", "runningReduceIndexed" -> true;
                default -> false;
            };
            if (!seeded && !reduced) return false;

            var parameters = callee.getParameters();
            var generics = callee.getTypeParameters();
            int callbackIndex = seeded ? 2 : 1;
            if (parameters.size() != callbackIndex + 1 ||
                parameters.get(0).getKind() != IrParameterKind.ExtensionReceiver ||
                !eligibleInlineBlock(parameters.get(callbackIndex)) ||
                !(parameters.get(0).getType() instanceof IrSimpleType receiver)) return false;

            // The pinned routines consume the seed or first element once. Their
            // selector types also prove the forward/reverse argument ordering.
            boolean reverse = operation.contains("Right");
            var receiverClass = IrTypesKt.getClassFqName(receiver);
            if (reverse && new FqName("kotlin.collections.Iterable").equals(receiverClass)) return false;
            IrType element;
            if (sequence) {
                if (!new FqName("kotlin.sequences.Sequence").equals(receiverClass) ||
                    receiver.getArguments().size() != 1 ||
                    !(receiver.getArguments().get(0) instanceof IrTypeProjection item)) return false;
                element = item.getType();
            } else if (text) {
                // Text folds and reductions consume each UTF-16 Char directly,
                // using the same forward/reverse callback shape as arrays.
                if (!new FqName("kotlin.CharSequence").equals(receiverClass) ||
                    !receiver.getArguments().isEmpty() ||
                    receiver.getNullability() == SimpleTypeNullability.MARKED_NULLABLE) return false;
                element = context.getIrBuiltIns().getCharType();
            } else {
                element = synchronousElement(receiver, reverse);
                if (element == null) return false;
            }
            boolean primitive = receiver.getArguments().isEmpty();
            int genericCount = primitive ? (seeded ? 1 : 0) : 2;
            if (generics.size() != genericCount ||
                (!primitive && !IrTypesKt.getDefaultType(generics.get(seeded ? 0 : 1)).equals(element))) return false;

            IrType accumulated;
            if (seeded) {
                accumulated = IrTypesKt.getDefaultType(generics.get(genericCount - 1));
                if (parameters.get(1).getKind() != IrParameterKind.Regular ||
                    !parameters.get(1).getType().equals(accumulated)) return false;
            } else {
                accumulated = primitive ? element : IrTypesKt.getDefaultType(generics.get(0));
                if (!primitive && !generics.get(1).getSuperTypes().contains(accumulated)) return false;
            }
            var first = reverse ? element : accumulated;
            var second = reverse ? accumulated : element;
            var callback = parameters.get(callbackIndex).getType();
            boolean signature = operation.contains("Indexed")
                ? hasTypeArguments(callback, "kotlin.Function3", context.getIrBuiltIns().getIntType(),
                    first, second, accumulated)
                : hasTypeArguments(callback, "kotlin.Function2", first, second, accumulated);
            if (!signature) return false;

            var result = callee.getReturnType();
            if (operation.startsWith("running") || operation.startsWith("scan"))
                return hasTypeArguments(result, "kotlin.collections.List", accumulated);
            return result.equals(operation.endsWith("OrNull") ? IrTypesKt.makeNullable(accumulated) : accumulated);
        }

        // Each delegation step retains the call whose type arguments are in
        // scope for the next helper. Nothing in the executable IR is substituted.
        private record InlineCall(IrCall expression, InlineCall caller) {
            IrSimpleFunction callee() { return expression.getSymbol().getOwner(); }
        }

        // A crossinline argument can be deferred. Only authored IR that
        // reaches exactly one direct or proven synchronous invoke admits it.
        private boolean invokesScriptBlockOnce(InlineCall call, IrValueParameter block,
                                               Set<IrSimpleFunctionSymbol> activeHelpers) {
            var callee = call.callee();
            var file = IrUtilsKt.getFileOrNull(callee);
            if (file == null || !scriptFiles.contains(file)) return false;
            int offset = callee.getStartOffset();
            if (offset < 0 || offset >= file.getFileEntry().getMaxOffset() ||
                !activeHelpers.add(callee.getSymbol())) return false;
            try {
                // Each path must end in one direct invoke or one proven script helper.
                if (callee.getBody() instanceof IrExpressionBody expression)
                    return invokesBlockOnEveryPath(expression.getExpression(), call, block, Set.of(), activeHelpers);
                return callee.getBody() instanceof IrBlockBody body &&
                    invokesBlockAfterForwarding(body.getStatements(), call, block, Set.of(), activeHelpers, true, Set.of());
            } finally {
                activeHelpers.remove(callee.getSymbol());
            }
        }

        private boolean invokesBlockAfterForwarding(List<IrStatement> statements, InlineCall call, IrValueParameter block,
                                                     Set<IrValueSymbol> enclosing,
                                                     Set<IrSimpleFunctionSymbol> activeHelpers, boolean requireReturn,
                                                     Set<IrValueSymbol> nonzero) {
            if (statements.isEmpty()) return false;
            var callee = call.callee();
            var forwarded = new HashSet<>(enclosing);
            var known = new HashSet<>(nonzero);
            int last = statements.size() - 1;
            for (int index = 0; index < last; index++) {
                var statement = statements.get(index);
                if (isGeneratedStatementHook(statement, callee, forwarded)) continue;
                if (!(statement instanceof IrVariable local) || local.isVar() ||
                    !isPureForwardedValue(local.getInitializer(), call, block, forwarded, known)) return false;
                var owner = signedIntegerOwner(local.getType());
                if (owner != null && isNonzeroRangeDivisor(local.getInitializer(), owner, known))
                    known.add(local.getSymbol());
                forwarded.add(local.getSymbol());
            }

            var terminal = statements.get(last);
            if (terminal instanceof IrReturn returned)
                return returned.getReturnTargetSymbol() == callee.getSymbol() &&
                    invokesBlockOnEveryPath(returned.getValue(), call, block, forwarded, activeHelpers, known);
            return !requireReturn && terminal instanceof IrExpression result &&
                invokesBlockOnEveryPath(result, call, block, forwarded, activeHelpers, known);
        }

        private boolean isGeneratedStatementHook(IrStatement statement, IrSimpleFunction callee,
                                                  Set<IrValueSymbol> forwarded) {
            if (!(statement instanceof IrWhen guarded) || guarded.getOrigin() != IrStatementOrigin.Companion.getIF())
                return false;
            var branches = guarded.getBranches();
            if (branches.isEmpty() || branches.size() > 2 ||
                branches.size() == 2 && (!(branches.get(1) instanceof IrElseBranch) ||
                    !(branches.get(1).getResult() instanceof IrGetObjectValue empty) ||
                    !empty.getType().equals(context.getIrBuiltIns().getUnitType()))) return false;
            var branch = branches.get(0);
            if (!(branch.getCondition() instanceof IrCall enabled) ||
                !isNamedCall(enabled, "godot.binding.ScriptBreaks.<get-on>", 1) ||
                !(enabled.getDispatchReceiver() instanceof IrGetObjectValue) ||
                !(branch.getResult() instanceof IrCall line)) return false;
            var args = line.getArguments();
            if ((!isNamedCall(line, "godot.binding.ScriptBreaks.line", 3) &&
                !isNamedCall(line, "godot.binding.ScriptBreaks.line", 4)) ||
                !(line.getDispatchReceiver() instanceof IrGetObjectValue) ||
                !(args.get(1) instanceof IrConst number) ||
                !(args.get(2) instanceof IrConst sourceName)) return false;
            var file = IrUtilsKt.getFileOrNull(callee);
            if (file == null) return false;
            var fileEntry = file.getFileEntry();
            var expectedSource = "res://scripts/" + Path.of(fileEntry.getName()).getFileName();
            var expectedLine = fileEntry.getLineNumber(statement.getStartOffset()) + 1;
            if (!Integer.valueOf(expectedLine).equals(number.getValue()) ||
                !expectedSource.equals(sourceName.getValue())) return false;

            // The source generator's optional snapshot array stores literal keys and already
            // available values. Reject arbitrary argument evaluation even on a debugger hook.
            if (args.size() == 3) return true;
            if (!(args.get(3) instanceof IrCall array) || !isNamedCall(array, "kotlin.arrayOf", 1) ||
                !(array.getArguments().get(0) instanceof IrVararg entries)) return false;
            var elements = entries.getElements();
            if (elements.size() % 2 != 0) return false;
            var parameters = callee.getParameters();
            for (int index = 0; index < elements.size(); index += 2) {
                if (!(elements.get(index) instanceof IrConst key) || !(key.getValue() instanceof String) ||
                    !(elements.get(index + 1) instanceof IrExpression value) ||
                    !(primitiveEqualityOperand(value) instanceof IrGetValue read) ||
                    !(parameters.contains(read.getSymbol().getOwner()) || forwarded.contains(read.getSymbol())))
                    return false;
            }
            return true;
        }

        private static List<? extends IrValueDeclaration> forwardingInputs(InlineCall call, Set<IrValueSymbol> forwarded) {
            var parameters = call.callee().getParameters();
            if (forwarded.isEmpty()) return parameters;
            var inputs = new ArrayList<IrValueDeclaration>(parameters);
            for (var symbol : forwarded) inputs.add(symbol.getOwner());
            return inputs;
        }

        private boolean isPureForwardedValue(IrExpression value, InlineCall call, IrValueParameter block,
                                             Set<IrValueSymbol> forwarded) {
            return isPureForwardedValue(value, call, block, forwarded, Set.of());
        }

        private boolean isPureForwardedValue(IrExpression value, InlineCall call, IrValueParameter block,
                                             Set<IrValueSymbol> forwarded, Set<IrValueSymbol> nonzero) {
            var parameters = forwardingInputs(call, forwarded);
            if (value instanceof IrGetValue read)
                return read.getSymbol() != block.getSymbol() &&
                    parameters.contains(read.getSymbol().getOwner());
            if (value instanceof IrConst) return true;
            if (value == null) return false;
            if (value instanceof IrBlock lowered && transparentNullChoice(lowered)) {
                var subject = (IrVariable) lowered.getStatements().get(0);
                if (!isPureForwardedValue(subject.getInitializer(), call, block, forwarded, nonzero)) return false;
                var branches = ((IrWhen) lowered.getStatements().get(1)).getBranches();
                if (lowered.getOrigin() == IrStatementOrigin.Companion.getELVIS()) {
                    // The null arm can compute a fallback. The nonnull arm is
                    // already proven to read the wrapper's exact temporary.
                    return isPureForwardedValue(branches.get(0).getResult(), call, block, forwarded, nonzero);
                }
                return isPureSafeWidening(branches.get(1).getResult(), subject);
            }

            // The invocation can compute its arguments without evaluating the callback.
            // Reuse the exact primitive-operation and nonzero-divisor proofs.
            var type = value.getType();
            var types = context.getIrBuiltIns();
            if (type.equals(types.getBooleanType()) && isBooleanGuard(value, parameters, call, symbol -> false, nonzero))
                return true;
            var owner = signedIntegerOwner(type);
            if (owner == null) owner = floatingPointOwner(type);
            if (type.equals(types.getCharType())) owner = "kotlin.Char";
            if (owner != null && isRangeEndpoint(value, type, owner, parameters, nonzero)) return true;

            return value instanceof IrWhen choice &&
                isPureChoice(choice, guard -> isBooleanGuard(guard, parameters, call, symbol -> false, nonzero),
                    result -> isPureForwardedValue(result, call, block, forwarded, nonzero));
        }

        private boolean isPureSafeWidening(IrExpression selected, IrVariable subject) {
            if (!(selected instanceof IrCall conversion) || conversion.getArguments().size() != 1)
                return false;
            var sourceType = IrTypesKt.makeNotNull(subject.getType());
            var from = signedIntegerOwner(sourceType);
            var to = signedIntegerOwner(conversion.getType());
            if (from == null || to == null || signedIntegerWidth(from) >= signedIntegerWidth(to) ||
                !isNamedCall(conversion, from + ".to" + to.substring("kotlin.".length()), 1))
                return false;
            var receiver = conversion.getArguments().get(0);
            if (receiver instanceof IrTypeOperatorCall cast && cast.getType().equals(sourceType) &&
                (cast.getOperator() == IrTypeOperator.IMPLICIT_CAST ||
                 cast.getOperator() == IrTypeOperator.IMPLICIT_NOTNULL))
                receiver = cast.getArgument();
            // The compiler has proven the temporary nonnull on this exact arm.
            return receiver instanceof IrGetValue read && read.getSymbol() == subject.getSymbol();
        }

        private boolean invokesBlockOnEveryPath(IrExpression result, InlineCall call, IrValueParameter block,
                                                Set<IrValueSymbol> forwarded, Set<IrSimpleFunctionSymbol> activeHelpers) {
            return invokesBlockOnEveryPath(result, call, block, forwarded, activeHelpers, Set.of());
        }

        private boolean invokesBlockOnEveryPath(IrExpression result, InlineCall call, IrValueParameter block,
                                                Set<IrValueSymbol> forwarded, Set<IrSimpleFunctionSymbol> activeHelpers,
                                                Set<IrValueSymbol> nonzero) {
            if (result instanceof IrBlock lowered) {
                var statements = lowered.getStatements();
                if (lowered.getOrigin() != IrStatementOrigin.Companion.getWHEN())
                    return invokesBlockAfterForwarding(statements, call, block, forwarded, activeHelpers, false, nonzero);
                if (statements.size() != 2 || !(statements.get(0) instanceof IrVariable subject) ||
                    subject.isVar() || !isPureWhenSubject(subject, call, forwarded) ||
                    !(statements.get(1) instanceof IrWhen conditional) ||
                    conditional.getOrigin() != IrStatementOrigin.Companion.getWHEN()) return false;
                return invokesBlockInBranches(conditional, call, block, subject, forwarded, activeHelpers, nonzero);
            }
            if (result instanceof IrTry attempted) {
                // The guarded body must already prove one callback attempt.
                // Catch and finally may recover, but cannot replay or expose it.
                var cleanup = attempted.getFinallyExpression();
                return invokesBlockOnEveryPath(attempted.getTryResult(), call, block, forwarded, activeHelpers, nonzero) &&
                    (cleanup == null || isPureCallbackRemainder(cleanup, call, block, forwarded)) &&
                    attempted.getCatches().stream().allMatch(caught ->
                        isPureCallbackRemainder(caught.getResult(), call, block, forwarded));
            }
            if (!(result instanceof IrWhen conditional))
                return result instanceof IrCall invoke &&
                    invokesCallbackOnce(invoke, call, block, forwarded, activeHelpers, nonzero);
            var origin = conditional.getOrigin();
            if (origin != IrStatementOrigin.Companion.getIF() && origin != IrStatementOrigin.Companion.getWHEN())
                return false;
            return invokesBlockInBranches(conditional, call, block, null, forwarded, activeHelpers, nonzero);
        }

        private boolean isPureCallbackRemainder(IrExpression expression, InlineCall call, IrValueParameter block,
                                                Set<IrValueSymbol> forwarded) {
            if (expression instanceof IrBlock body && body.getOrigin() == null)
                return body.getStatements().stream().allMatch(statement ->
                    isGeneratedStatementHook(statement, call.callee(), forwarded) ||
                    statement instanceof IrExpression item && isPureCallbackRemainder(item, call, block, forwarded));
            if (expression instanceof IrGetObjectValue unit &&
                unit.getType().equals(context.getIrBuiltIns().getUnitType())) return true;
            if (expression instanceof IrTypeOperatorCall conversion &&
                conversion.getOperator() == IrTypeOperator.IMPLICIT_COERCION_TO_UNIT)
                return isPureCallbackRemainder(conversion.getArgument(), call, block, forwarded);
            return isPureForwardedValue(expression, call, block, forwarded);
        }

        private boolean isPureWhenSubject(IrVariable subject, InlineCall call, Set<IrValueSymbol> forwarded) {
            var type = subject.getType();
            var initializer = subject.getInitializer();
            if (initializer == null || !initializer.getType().equals(type)) return false;
            var types = context.getIrBuiltIns();
            var parameters = forwardingInputs(call, forwarded);

            if (initializer instanceof IrGetValue read && forwarded.contains(read.getSymbol())) return true;
            // Prove computed subjects without moving their evaluation.
            if (type.equals(types.getBooleanType())) return isBooleanGuard(initializer, parameters, call, symbol -> false);
            if (type.equals(types.getIntType())) return isRangeEndpoint(initializer, type, "kotlin.Int", parameters);
            if (type.equals(types.getLongType())) return isRangeEndpoint(initializer, type, "kotlin.Long", parameters);
            if (type.equals(types.getCharType())) return isRangeEndpoint(initializer, type, "kotlin.Char", parameters);
            var floatingOwner = floatingPointOwner(type);
            if (floatingOwner != null) return isRangeEndpoint(initializer, type, floatingOwner, parameters);
            return (type.equals(types.getAnyType()) || type.equals(types.getAnyNType())) &&
                isPureTypeOperand(initializer, call);
        }

        private boolean isPureTypeOperand(IrExpression operand, InlineCall call) {
            if (operand instanceof IrGetValue read)
                return call.callee().getParameters().contains(read.getSymbol().getOwner());
            if (operand instanceof IrConst constant) return constant.getValue() == null;
            var types = context.getIrBuiltIns();
            // Widening to Any? cannot run a user cast or add a null assertion.
            if (operand instanceof IrTypeOperatorCall conversion &&
                conversion.getOperator() == IrTypeOperator.IMPLICIT_CAST &&
                conversion.getTypeOperand().equals(types.getAnyNType()))
                return isPureTypeOperand(conversion.getArgument(), call);
            if (!(operand instanceof IrWhen choice) ||
                !choice.getType().equals(types.getAnyType()) && !choice.getType().equals(types.getAnyNType()))
                return false;

            // The original if/when and the subsequent type check stay where
            // Kotlin put them. Prove each possible selected value and guard.
            return isPureChoice(choice, guard -> isPureBooleanGuard(guard, call),
                result -> isPureTypeOperand(result, call));
        }

        private boolean invokesBlockInBranches(IrWhen conditional, InlineCall call, IrValueParameter block,
                                               IrVariable subject, Set<IrValueSymbol> forwarded,
                                               Set<IrSimpleFunctionSymbol> activeHelpers, Set<IrValueSymbol> nonzero) {
            var branches = conditional.getBranches();
            var inputs = new HashSet<>(forwarded);
            var signedSubject = subject != null && signedIntegerOwner(subject.getType()) != null;
            if (signedSubject) inputs.add(subject.getSymbol());
            var parameters = forwardingInputs(call, inputs);
            if (branches.isEmpty() || !(branches.get(branches.size() - 1) instanceof IrElseBranch)) return false;
            // Prove each guard before recording its reachable true/false facts.
            // Facts apply to arguments evaluated here, not another helper's body.
            var fallthrough = new HashSet<>(nonzero);
            if (signedSubject && isNonzeroRangeDivisor(subject.getInitializer(), signedIntegerOwner(subject.getType()), nonzero))
                fallthrough.add(subject.getSymbol());
            for (var branch : branches) {
                var taken = new HashSet<>(fallthrough);
                if (!(branch instanceof IrElseBranch)) {
                    var guard = branch.getCondition();
                    if (subject == null) {
                        if (!isBooleanGuard(guard, parameters, call, symbol -> false, fallthrough)) return false;
                        collectNonzeroOn(guard, true, taken);
                        collectNonzeroOn(guard, false, fallthrough);
                    } else {
                        if (!isSubjectCase(guard, subject, call)) return false;
                        if (signedSubject) {
                            collectSubjectNonzeroOn(guard, subject, true, taken);
                            collectSubjectNonzeroOn(guard, subject, false, fallthrough);
                        }
                    }
                }
                var result = branch.getResult();
                if (result instanceof IrCall invoke) {
                    if (!invokesCallbackOnce(invoke, call, block, inputs, activeHelpers, taken)) return false;
                } else if (!invokesBlockOnEveryPath(result, call, block, inputs, activeHelpers, taken)) {
                    return false;
                }
            }
            return true;
        }

        private void collectSubjectNonzeroOn(IrExpression guard, IrVariable subject, boolean taken,
                                             Set<IrValueSymbol> facts) {
            if (guard instanceof IrWhen labels && labels.getOrigin() == IrStatementOrigin.Companion.getWHEN_COMMA()) {
                // The caller proved the exact comma-label lowering. Only the
                // false edge establishes that neither label matched.
                if (!taken) {
                    collectSubjectNonzeroOn(labels.getBranches().get(0).getCondition(), subject, false, facts);
                    collectSubjectNonzeroOn(labels.getBranches().get(1).getResult(), subject, false, facts);
                }
                return;
            }
            collectNonzeroOn(guard, taken, facts);
            if (facts.contains(subject.getSymbol()) && subject.getInitializer() instanceof IrGetValue read &&
                read.getType().equals(subject.getType()))
                facts.add(read.getSymbol());
        }

        private boolean isSubjectCase(IrExpression guard, IrVariable subject, InlineCall call) {
            if (guard instanceof IrWhen grouped &&
                (grouped.getOrigin() == IrStatementOrigin.Companion.getOROR() ||
                 grouped.getOrigin() == IrStatementOrigin.Companion.getWHEN_COMMA())) {
                var branches = grouped.getBranches();
                // Comma-separated labels lower to a short-circuit OR: each
                // alternative must independently prove a safe subject test.
                return branches.size() == 2 && branches.get(1) instanceof IrElseBranch &&
                    branches.get(0).getResult() instanceof IrConst matched && Boolean.TRUE.equals(matched.getValue()) &&
                    isSubjectCase(branches.get(0).getCondition(), subject, call) &&
                    isSubjectCase(branches.get(1).getResult(), subject, call);
            }
            if (guard instanceof IrTypeOperatorCall test && isInstanceTest(test)) {
                return test.getArgument() instanceof IrGetValue read && read.getSymbol() == subject.getSymbol() &&
                    isConcreteTypeTest(test.getTypeOperand(), call);
            }
            if (!(guard instanceof IrCall equal)) return false;
            var types = context.getIrBuiltIns();
            var type = subject.getType();
            var floatingOwner = floatingPointOwner(type);
            // Float and Double labels use IEEE equality, including NaN and signed zero.
            var equality = floatingOwner != null && type instanceof IrSimpleType simple
                ? types.getIeee754equalsFunByOperandType().get(simple.getClassifier()) : types.getEqeqSymbol();
            if (equal.getSymbol() != equality)
                return isPrimitiveRangeSubjectCase(equal, subject, call.callee());
            if (equal.getArguments().size() != 2) return false;
            var left = primitiveEqualityOperand(equal.getArguments().get(0));
            if (!(left instanceof IrGetValue read) || read.getSymbol() != subject.getSymbol()) return false;
            var right = primitiveEqualityOperand(equal.getArguments().get(1));
            var callee = call.callee();
            var parameters = callee.getParameters();
            // Keep the case test in its original branch and prove its label
            // cannot invoke user code before the block.
            if (type.equals(types.getBooleanType())) return right != null && isPureBooleanGuard(right, call);
            if (type.equals(types.getIntType())) return isRangeEndpoint(right, type, "kotlin.Int", parameters);
            if (type.equals(types.getLongType())) return isRangeEndpoint(right, type, "kotlin.Long", parameters);
            if (floatingOwner != null) return isRangeEndpoint(right, type, floatingOwner, parameters);
            return type.equals(types.getCharType()) && isRangeEndpoint(right, type, "kotlin.Char", parameters);
        }

        private String signedIntegerOwner(IrType type) {
            var types = context.getIrBuiltIns();
            if (type.equals(types.getByteType())) return "kotlin.Byte";
            if (type.equals(types.getShortType())) return "kotlin.Short";
            if (type.equals(types.getIntType())) return "kotlin.Int";
            if (type.equals(types.getLongType())) return "kotlin.Long";
            return null;
        }

        private String floatingPointOwner(IrType type) {
            var types = context.getIrBuiltIns();
            if (type.equals(types.getFloatType())) return "kotlin.Float";
            if (type.equals(types.getDoubleType())) return "kotlin.Double";
            return null;
        }

        private static boolean isInstanceTest(IrTypeOperatorCall call) {
            return call.getOperator() == IrTypeOperator.INSTANCEOF || call.getOperator() == IrTypeOperator.NOT_INSTANCEOF;
        }

        private static boolean isConcreteTypeTest(IrType type, InlineCall call) {
            if (!(type instanceof IrSimpleType target)) return false;
            if (target.getClassifier() instanceof IrClassSymbol)
                return target.getArguments().stream().allMatch(argument -> argument instanceof IrStarProjection);
            return isResolvedReifiedClass(type, call);
        }

        private static boolean isResolvedReifiedClass(IrType type, InlineCall call) {
            if (!(type instanceof IrSimpleType simple)) return false;
            if (simple.getClassifier() instanceof IrClassSymbol)
                return simple.getArguments().stream().allMatch(argument -> argument instanceof IrStarProjection ||
                    argument instanceof IrTypeProjection projection && isResolvedReifiedClass(projection.getType(), call));
            if (call == null || !simple.getArguments().isEmpty() ||
                !(simple.getClassifier() instanceof IrTypeParameterSymbol parameter) ||
                !parameter.getOwner().isReified()) return false;

            // A forwarded actual belongs to the caller's scope, including
            // type arguments inside projections. Resolve by declaration
            // identity and stop if a parameter cannot be proven concrete.
            var typeParameters = call.callee().getTypeParameters();
            int index = typeParameters.indexOf(parameter.getOwner());
            var arguments = call.expression().getTypeArguments();
            return index >= 0 && arguments.size() == typeParameters.size() &&
                isResolvedReifiedClass(arguments.get(index), call.caller());
        }

        private boolean isPrimitiveRangeSubjectCase(IrCall guard, IrVariable subject, IrSimpleFunction callee) {
            if (isNamedCall(guard, "kotlin.Boolean.not", 1) &&
                guard.getDispatchReceiver() instanceof IrCall negated) guard = negated;
            var membership = primitiveRangeMembership(guard);
            return membership != null && membership.subject().getSymbol() == subject.getSymbol() &&
                isPureRangeMembership(membership, callee.getParameters(), Set.of());
        }

        private record PrimitiveRangeMembership(IrGetValue subject, IrCall bounds, String owner, boolean halfOpen) {}

        private PrimitiveRangeMembership primitiveRangeMembership(IrCall membership) {
            if (membership.getArguments().size() != 2 ||
                !(membership.getArguments().get(1) instanceof IrGetValue read) ||
                !(membership.getDispatchReceiver() instanceof IrCall bounds)) return null;
            var type = read.getType();
            var types = context.getIrBuiltIns();
            String kind;
            if (type.equals(types.getLongType())) kind = "Long";
            else if (type.equals(types.getIntType())) kind = "Int";
            else if (type.equals(types.getCharType())) kind = "Char";
            else return null;

            String owner = "kotlin." + kind;
            boolean halfOpen = isNamedCall(bounds, owner + ".rangeUntil", 2);
            if (!isNamedCall(membership, "kotlin.ranges." + kind + "Range.contains", 2) ||
                !halfOpen && !isNamedCall(bounds, owner + ".rangeTo", 2)) return null;
            return new PrimitiveRangeMembership(read, bounds, owner, halfOpen);
        }

        private boolean isPureRangeMembership(PrimitiveRangeMembership membership,
                                              List<? extends IrValueDeclaration> parameters, Set<IrValueSymbol> nonzero) {
            // The resolved primitive construction and membership remain in source order.
            // Bound arithmetic must also be safe before evaluating the guard.
            return membership.bounds().getArguments().stream().allMatch(endpoint ->
                isRangeEndpoint(endpoint, membership.subject().getType(), membership.owner(), parameters, nonzero));
        }

        private boolean isRangeEndpoint(IrExpression endpoint, IrType type, String owner,
                                        List<? extends IrValueDeclaration> parameters) {
            return isRangeEndpoint(endpoint, type, owner, parameters, Set.of());
        }

        private boolean isRangeEndpoint(IrExpression endpoint, IrType type, String owner,
                                        List<? extends IrValueDeclaration> parameters, Set<IrValueSymbol> nonzero) {
            if (endpoint == null || !endpoint.getType().equals(type)) return false;
            if (endpoint instanceof IrConst) return true;
            if (endpoint instanceof IrGetValue read) return parameters.contains(read.getSymbol().getOwner());
            if (endpoint instanceof IrWhen choice) {
                var branches = choice.getBranches();
                var origin = choice.getOrigin();
                if (origin != IrStatementOrigin.Companion.getIF() && origin != IrStatementOrigin.Companion.getWHEN())
                    return false;
                if (branches.size() < 2 || !(branches.get(branches.size() - 1) instanceof IrElseBranch)) return false;
                // FIR flattens else-if chains into the same ordered branches as a when.
                // First-match order lets each result use facts from its own guard
                // and the false edges of preceding guards, without moving evaluation.
                var fallthrough = new HashSet<>(nonzero);
                for (var branch : branches) {
                    var resultFacts = new HashSet<>(fallthrough);
                    if (!(branch instanceof IrElseBranch)) {
                        if (!isParameterBooleanGuard(branch.getCondition(), parameters, fallthrough)) return false;
                        collectNonzeroOn(branch.getCondition(), true, resultFacts);
                        collectNonzeroOn(branch.getCondition(), false, fallthrough);
                    }
                    if (!isRangeEndpoint(branch.getResult(), type, owner, parameters, resultFacts)) return false;
                }
                return true;
            }
            if (!(endpoint instanceof IrCall operation)) return false;
            if (owner.equals("kotlin.Float") || owner.equals("kotlin.Double")) {
                if (operation.getArguments().size() == 1) {
                    var operand = operation.getArguments().get(0);
                    var integerOwner = operand == null ? null : signedIntegerOwner(operand.getType());
                    var conversion = owner.equals("kotlin.Float") ? ".toFloat" : ".toDouble";
                    // Prove the input at its original integer width. The resolved
                    // conversion retains Kotlin's floating-point rounding.
                    if (integerOwner != null && isNamedCall(operation, integerOwner + conversion, 1))
                        return isRangeEndpoint(operand, operand.getType(), integerOwner, parameters, nonzero);
                }
                // Keep the resolved width conversion. Mixed-width comparisons
                // also use Float.toDouble before the Double comparison.
                var types = context.getIrBuiltIns();
                if (owner.equals("kotlin.Float") && isNamedCall(operation, "kotlin.Double.toFloat", 1)) {
                    return isRangeEndpoint(operation.getArguments().get(0), types.getDoubleType(),
                                           "kotlin.Double", parameters, nonzero);
                }
                if (owner.equals("kotlin.Double") && isNamedCall(operation, "kotlin.Float.toDouble", 1)) {
                    return isRangeEndpoint(operation.getArguments().get(0), types.getFloatType(),
                                           "kotlin.Float", parameters, nonzero);
                }
                // Unlike the integer operators, division and remainder by a
                // floating-point zero cannot throw. Kotlin still evaluates the
                // resolved operation, including NaN, infinities and signed zero.
                boolean pure = isNamedCall(operation, owner + ".unaryMinus", 1) ||
                    isBasicArithmetic(operation, owner) || isDivisionOrRemainder(operation, owner);
                return pure && operation.getArguments().stream()
                    .allMatch(operand -> isRangeEndpoint(operand, type, owner, parameters, nonzero));
            }
            if (owner.equals("kotlin.Char")) {
                if (isNamedCall(operation, "kotlin.Int.toChar", 1)) {
                    return isRangeEndpoint(operation.getArguments().get(0), context.getIrBuiltIns().getIntType(),
                                           "kotlin.Int", parameters, nonzero);
                }
                // These built-ins take an Int offset and return a wrapping Char.
                // Char.minus(Char) returns Int and cannot be this endpoint.
                if (!isNamedCall(operation, "kotlin.Char.plus", 2) &&
                    !isNamedCall(operation, "kotlin.Char.minus", 2)) return false;
                return isRangeEndpoint(operation.getArguments().get(0), type, owner, parameters, nonzero) &&
                    isRangeEndpoint(operation.getArguments().get(1), context.getIrBuiltIns().getIntType(),
                                    "kotlin.Int", parameters, nonzero);
            }
            // Prove the original primitive conversion's input at its own width.
            // Kotlin owns rounding, saturation and NaN conversion.
            if (operation.getArguments().size() == 1) {
                var operand = operation.getArguments().get(0);
                var sourceInteger = operand == null ? null : signedIntegerOwner(operand.getType());
                var targetInteger = signedIntegerOwner(type);
                if (sourceInteger != null && targetInteger != null &&
                    isNamedCall(operation, sourceInteger + ".to" + targetInteger.substring("kotlin.".length()), 1)) {
                    // Retain Kotlin's low-bit narrowing and signed widening.
                    return isRangeEndpoint(operand, operand.getType(), sourceInteger, parameters, nonzero);
                }
                var floatingOwner = operand == null ? null : floatingPointOwner(operand.getType());
                if (floatingOwner != null &&
                    (owner.equals("kotlin.Int") && isNamedCall(operation, floatingOwner + ".toInt", 1) ||
                     owner.equals("kotlin.Long") && isNamedCall(operation, floatingOwner + ".toLong", 1))) {
                    return isRangeEndpoint(operand, operand.getType(), floatingOwner, parameters, nonzero);
                }
            }
            if (owner.equals("kotlin.Int") && isNamedCall(operation, "kotlin.<get-code>", 1)) {
                return isRangeEndpoint(operation.getArguments().get(0), context.getIrBuiltIns().getCharType(),
                                       "kotlin.Char", parameters, nonzero);
            }
            if (owner.equals("kotlin.Long") && operation.getArguments().size() == 2) {
                // Mixed Int/Long arithmetic has a Long result. Check each
                // operand at its own width and retain Kotlin's original overflow.
                var left = operation.getArguments().get(0);
                var right = operation.getArguments().get(1);
                var intType = context.getIrBuiltIns().getIntType();
                if (left != null && left.getType().equals(intType) &&
                    isSafeMixedIntegerArithmetic(operation, "kotlin.Int", owner, nonzero)) {
                    return isRangeEndpoint(left, intType, "kotlin.Int", parameters, nonzero) &&
                        isRangeEndpoint(right, type, owner, parameters, nonzero);
                }
                if (right != null && right.getType().equals(intType) &&
                    isSafeMixedIntegerArithmetic(operation, owner, "kotlin.Int", nonzero)) {
                    return isRangeEndpoint(left, type, owner, parameters, nonzero) &&
                        isRangeEndpoint(right, intType, "kotlin.Int", parameters, nonzero);
                }
            }
            if (isSignedRotation(operation, owner)) {
                // Rotation masks the distance at the resolved receiver width.
                return isRangeEndpoint(operation.getArguments().get(0), type, owner, parameters, nonzero) &&
                    isRangeEndpoint(operation.getArguments().get(1), context.getIrBuiltIns().getIntType(),
                                    "kotlin.Int", parameters, nonzero);
            }
            if (isNamedCall(operation, owner + ".shl", 2) || isNamedCall(operation, owner + ".shr", 2) ||
                isNamedCall(operation, owner + ".ushr", 2)) {
                // Both receiver widths take an Int distance. Keep Kotlin's original
                // shift so signed and oversized distances are masked as usual.
                return isRangeEndpoint(operation.getArguments().get(0), type, owner, parameters, nonzero) &&
                    isRangeEndpoint(operation.getArguments().get(1), context.getIrBuiltIns().getIntType(),
                                    "kotlin.Int", parameters, nonzero);
            }
            if (isDivisionOrRemainder(operation, owner)) {
                // Keep the resolved operation, including Kotlin's signed overflow behavior.
                // The divisor must be nonzero and both operands must still be pure.
                if (!isNonzeroRangeDivisor(operation.getArguments().get(1), owner, nonzero)) return false;
            } else if (!isBasicArithmetic(operation, owner) &&
                !isNamedCall(operation, owner + ".and", 2) &&
                !isNamedCall(operation, owner + ".or", 2) &&
                !isNamedCall(operation, owner + ".xor", 2) &&
                !isNamedCall(operation, owner + ".inv", 1) &&
                !isNamedCall(operation, owner + ".unaryMinus", 1)) {
                return false;
            }
            return operation.getArguments().stream().allMatch(operand -> isRangeEndpoint(operand, type, owner, parameters, nonzero));
        }

        private boolean isSignedRotation(IrCall call, String owner) {
            if (!isNamedCall(call, "kotlin.rotateLeft", 2) && !isNamedCall(call, "kotlin.rotateRight", 2))
                return false;
            var value = call.getArguments().get(0);
            var distance = call.getArguments().get(1);
            return value != null && distance != null && value.getType().equals(call.getType()) &&
                owner.equals(signedIntegerOwner(value.getType())) &&
                distance.getType().equals(context.getIrBuiltIns().getIntType());
        }

        private static boolean isBasicArithmetic(IrCall call, String owner) {
            return isNamedCall(call, owner + ".plus", 2) || isNamedCall(call, owner + ".minus", 2) ||
                isNamedCall(call, owner + ".times", 2);
        }

        private static boolean isDivisionOrRemainder(IrCall call, String owner) {
            return isNamedCall(call, owner + ".div", 2) || isNamedCall(call, owner + ".rem", 2);
        }

        private boolean isSafeMixedIntegerArithmetic(IrCall call, String receiverOwner, String divisorOwner,
                                                       Set<IrValueSymbol> nonzero) {
            return isBasicArithmetic(call, receiverOwner) || isDivisionOrRemainder(call, receiverOwner) &&
                isNonzeroRangeDivisor(call.getArguments().get(1), divisorOwner, nonzero);
        }

        private boolean isNonzeroRangeDivisor(IrExpression divisor, String owner, Set<IrValueSymbol> nonzero) {
            if (divisor instanceof IrConst constant)
                return constant.getValue() instanceof Number number && number.longValue() != 0L;
            if (divisor instanceof IrGetValue read)
                return owner.equals(signedIntegerOwner(read.getType())) && nonzero.contains(read.getSymbol());
            if (divisor instanceof IrWhen choice)
                return isNonzeroChoice(choice, owner, nonzero);
            if (!(divisor instanceof IrCall operation)) return false;
            var widened = widenedSignedOperand(operation);
            if (widened != null && owner.equals(signedIntegerOwner(operation.getType())))
                return isNonzeroRangeDivisor(widened, signedIntegerOwner(widened.getType()), nonzero);
            // A rotation permutes the same bits. The endpoint proof independently checks
            // that both the input and the distance can be read without side effects.
            if (isSignedRotation(operation, owner))
                return isNonzeroRangeDivisor(operation.getArguments().get(0), owner, nonzero);
            // Any forced set bit excludes zero. The caller still checks purity
            // for every evaluated operand, even one whose value cannot affect that bit.
            if (knownIntegerBits(operation, owner).ones() != 0L) return true;
            // Negating even MIN_VALUE cannot turn a nonzero integer into zero.
            if (isNamedCall(operation, owner + ".unaryMinus", 1))
                return isNonzeroRangeDivisor(operation.getArguments().get(0), owner, nonzero);
            if (isNamedCall(operation, owner + ".plus", 2) &&
                (isIncrementedBoundedBits(operation.getArguments().get(0), operation.getArguments().get(1), owner) ||
                 isIncrementedBoundedBits(operation.getArguments().get(1), operation.getArguments().get(0), owner)))
                return true;
            if (isNonzeroBoundedArithmetic(operation, owner)) return true;
            if (isNamedCall(operation, owner + ".and", 2)) {
                var left = operation.getArguments().get(0);
                var right = operation.getArguments().get(1);
                if (isNonzeroLowestBit(left, right, owner, nonzero) ||
                    isNonzeroLowestBit(right, left, owner, nonzero)) return true;
            }
            if (isNamedCall(operation, owner + ".xor", 2)) {
                var left = operation.getArguments().get(0);
                var right = operation.getArguments().get(1);
                if (isNonzeroOffsetXor(left, right, owner) || isNonzeroOffsetXor(right, left, owner)) return true;
            }
            if (isNamedCall(operation, owner + ".times", 2)) {
                // Same-width multiplication wraps modulo 2^32 or 2^64. An odd factor
                // is invertible modulo that power of two, so it cannot map nonzero to zero.
                var left = operation.getArguments().get(0);
                var right = operation.getArguments().get(1);
                if (left == null || right == null || !owner.equals(signedIntegerOwner(operation.getType())) ||
                    !left.getType().equals(operation.getType()) || !right.getType().equals(operation.getType()))
                    return false;
                return (knownIntegerBits(left, owner).ones() & 1L) != 0L && isNonzeroRangeDivisor(right, owner, nonzero) ||
                    (knownIntegerBits(right, owner).ones() & 1L) != 0L && isNonzeroRangeDivisor(left, owner, nonzero);
            }
            // OR keeps every set bit from either operand. The caller also proves
            // purity for both operands, including the side with unknown bits.
            return isNamedCall(operation, owner + ".or", 2) &&
                (isNonzeroRangeDivisor(operation.getArguments().get(0), owner, nonzero) ||
                 isNonzeroRangeDivisor(operation.getArguments().get(1), owner, nonzero));
        }

        private boolean isNonzeroOffsetXor(IrExpression direct, IrExpression shifted, String owner) {
            // Addition or subtraction of a nonzero same-width constant
            // changes the bit pattern even when signed arithmetic wraps.
            return direct instanceof IrGetValue read && owner.equals(signedIntegerOwner(read.getType())) &&
                shifted instanceof IrCall offset && offset.getType().equals(read.getType()) &&
                (isNamedCall(offset, owner + ".plus", 2) || isNamedCall(offset, owner + ".minus", 2)) &&
                offset.getArguments().get(0) instanceof IrGetValue base && base.getSymbol() == read.getSymbol() &&
                offset.getArguments().get(1) instanceof IrConst step && step.getType().equals(read.getType()) &&
                step.getValue() instanceof Number number && number.longValue() != 0L;
        }

        private boolean isNonzeroLowestBit(IrExpression direct, IrExpression negated, String owner,
                                          Set<IrValueSymbol> nonzero) {
            // At fixed width, x & -x retains just the least significant set
            // bit, including the sign bit for MIN_VALUE.
            return direct instanceof IrGetValue read &&
                negated instanceof IrCall minus && isNamedCall(minus, owner + ".unaryMinus", 1) &&
                minus.getArguments().get(0) instanceof IrGetValue other && other.getSymbol() == read.getSymbol() &&
                isNonzeroRangeDivisor(read, owner, nonzero);
        }

        private boolean isNonzeroBoundedArithmetic(IrCall operation, String owner) {
            boolean sum = isNamedCall(operation, owner + ".plus", 2);
            boolean product = isNamedCall(operation, owner + ".times", 2);
            if (!sum && !product && !isNamedCall(operation, owner + ".minus", 2)) return false;
            var left = operation.getArguments().get(0);
            var right = operation.getArguments().get(1);
            if (left == null || right == null || !left.getType().equals(operation.getType()) ||
                !right.getType().equals(operation.getType()) || !owner.equals(signedIntegerOwner(operation.getType())))
                return false;

            // Known bits bound the operand bit patterns as unsigned integers.
            // The bounds remain conservative for correlated or sparse operands.
            long mask = -1L >>> (64 - signedIntegerWidth(owner));
            var leftBits = knownIntegerBits(left, owner);
            var rightBits = knownIntegerBits(right, owner);
            long leftMax = mask & ~leftBits.zeros();
            long rightMax = mask & ~rightBits.zeros();
            if (sum) {
                // At least one operand is nonzero, and even the largest sum stays
                // within the primitive width. Subtract first to avoid host overflow.
                if ((leftBits.ones() | rightBits.ones()) != 0L &&
                    Long.compareUnsigned(leftMax, mask - rightMax) <= 0)
                    return true;
                // A primitive sum can wrap once. If even its minimum exceeds
                // the wrap point, the wrapped result cannot be zero.
                long rightMin = rightBits.ones();
                return rightMin != 0L &&
                    Long.compareUnsigned(leftBits.ones(), mask - rightMin + 1L) > 0;
            }
            if (product) {
                // Two nonzero factors stay nonzero when even their maximum
                // product fits the width. Divide before multiplying on the host.
                return leftBits.ones() != 0L && rightBits.ones() != 0L &&
                    Long.compareUnsigned(leftMax, Long.divideUnsigned(mask, rightMax)) <= 0;
            }
            // Modular subtraction can reach zero only for equal bit patterns.
            return Long.compareUnsigned(leftMax, rightBits.ones()) < 0 ||
                Long.compareUnsigned(rightMax, leftBits.ones()) < 0;
        }

        private boolean isNonzeroChoice(IrWhen choice, String owner, Set<IrValueSymbol> nonzero) {
            var branches = choice.getBranches();
            if (branches.size() < 2 || !(branches.get(branches.size() - 1) instanceof IrElseBranch))
                return false;
            // The divisor is nonzero only if every reachable result is nonzero.
            // A preceding zero guard's false edge also applies to subsequent arms.
            var fallthrough = new HashSet<>(nonzero);
            for (var branch : branches) {
                var facts = new HashSet<>(fallthrough);
                if (!(branch instanceof IrElseBranch))
                    collectNonzeroOn(branch.getCondition(), true, facts);
                if (!isNonzeroRangeDivisor(branch.getResult(), owner, facts)) return false;
                if (!(branch instanceof IrElseBranch))
                    collectNonzeroOn(branch.getCondition(), false, fallthrough);
            }
            return true;
        }

        private void collectNonzeroOn(IrExpression condition, boolean taken, Set<IrValueSymbol> facts) {
            if (condition instanceof IrWhen choice && shortCircuitOperand(choice) != null) {
                // A true AND or a false OR proves both operands had the same outcome.
                boolean and = choice.getOrigin() == IrStatementOrigin.Companion.getANDAND();
                if (taken == and) {
                    var branches = choice.getBranches();
                    collectNonzeroOn(branches.get(0).getCondition(), taken, facts);
                    collectNonzeroOn(branches.get(and ? 0 : 1).getResult(), taken, facts);
                }
                return;
            }
            if (!(condition instanceof IrCall call)) return;
            if (isNamedCall(call, "kotlin.Boolean.not", 1)) {
                collectNonzeroOn(call.getDispatchReceiver(), !taken, facts);
                return;
            }
            // The same outcome rule applies to the eager built-ins. Purity of
            // both operands is checked separately.
            if (isNamedCall(call, taken ? "kotlin.Boolean.and" : "kotlin.Boolean.or", 2)) {
                collectNonzeroOn(call.getDispatchReceiver(), taken, facts);
                collectNonzeroOn(call.getArguments().get(1), taken, facts);
                return;
            }
            var membership = primitiveRangeMembership(call);
            if (membership != null) {
                collectSignedRangeNonzero(membership, taken, facts);
                return;
            }
            if (call.getArguments().size() != 2 || call.getSuperQualifierSymbol() != null) return;
            var types = context.getIrBuiltIns();
            var symbol = call.getSymbol();
            boolean equality = symbol == types.getEqeqSymbol();
            var left = equality ? primitiveEqualityOperand(call.getArguments().get(0)) : call.getArguments().get(0);
            var right = equality ? primitiveEqualityOperand(call.getArguments().get(1)) : call.getArguments().get(1);
            if (left == null || right == null || !(left.getType() instanceof IrSimpleType type)) return;
            var classifier = type.getClassifier();
            var comparison = signedComparedValue(left, right);
            boolean parameterOnLeft = comparison != null;
            if (!parameterOnLeft) comparison = signedComparedValue(right, left);
            if (comparison == null) return;

            // A resolved signed comparison proves nonzero when substituting
            // zero for the parameter would put execution on the other edge.
            // Lossless widening preserves that substitution, even at signed limits.
            long bound = comparison.bound();
            long leftAtZero = parameterOnLeft ? 0L : bound;
            long rightAtZero = parameterOnLeft ? bound : 0L;
            boolean atZero;
            if (equality) {
                atZero = leftAtZero == rightAtZero;
            } else if (symbol == types.getLessFunByOperandType().get(classifier)) {
                atZero = leftAtZero < rightAtZero;
            } else if (symbol == types.getGreaterFunByOperandType().get(classifier)) {
                atZero = leftAtZero > rightAtZero;
            } else if (symbol == types.getLessOrEqualFunByOperandType().get(classifier)) {
                atZero = leftAtZero <= rightAtZero;
            } else if (symbol == types.getGreaterOrEqualFunByOperandType().get(classifier)) {
                atZero = leftAtZero >= rightAtZero;
            } else {
                return;
            }
            if (atZero != taken) facts.add(comparison.binding());
        }

        private void collectSignedRangeNonzero(PrimitiveRangeMembership membership, boolean taken,
                                               Set<IrValueSymbol> facts) {
            var subject = membership.subject();
            var declaration = subject.getSymbol().getOwner();
            if (signedIntegerOwner(subject.getType()) == null ||
                !(declaration instanceof IrValueParameter || declaration instanceof IrVariable local && !local.isVar()))
                return;
            var arguments = membership.bounds().getArguments();
            if (arguments.stream().anyMatch(endpoint -> endpoint == null || !endpoint.getType().equals(subject.getType())))
                return;
            var start = signedLiteral(arguments.get(0), membership.owner());
            var end = signedLiteral(arguments.get(1), membership.owner());
            if (start == null || end == null) return;
            // Evaluate membership at zero without computing an exclusive end minus one.
            boolean zeroMatches = start <= 0 && (membership.halfOpen() ? end > 0 : end >= 0);
            if (zeroMatches != taken) facts.add(subject.getSymbol());
        }

        private record SignedComparison(IrValueSymbol binding, long bound) {}

        private SignedComparison signedComparedValue(IrExpression operand, IrExpression literal) {
            var owner = signedIntegerOwner(operand.getType());
            if (owner == null || !literal.getType().equals(operand.getType())) return null;
            var bound = signedLiteral(literal, owner);
            if (bound == null) return null;
            while (operand instanceof IrCall call) {
                operand = widenedSignedOperand(call);
                if (operand == null) return null;
            }
            if (!(operand instanceof IrGetValue read)) return null;
            var declaration = read.getSymbol().getOwner();
            return declaration instanceof IrValueParameter || declaration instanceof IrVariable local && !local.isVar()
                ? new SignedComparison(read.getSymbol(), bound) : null;
        }

        private static Long signedLiteral(IrExpression expression, String owner) {
            if (expression instanceof IrConst constant && constant.getValue() instanceof Number number)
                return number.longValue();
            // K2 retains an explicit unaryMinus for some signed constants,
            // such as a negative literal in an equality test.
            if (expression instanceof IrCall operation && isNamedCall(operation, owner + ".unaryMinus", 1) &&
                operation.getArguments().get(0) instanceof IrConst constant &&
                constant.getType().equals(expression.getType()) && constant.getValue() instanceof Number number) {
                if (owner.equals("kotlin.Long")) return -number.longValue();
                if (owner.equals("kotlin.Int")) return (long) -number.intValue();
            }
            return null;
        }

        private IrExpression widenedSignedOperand(IrCall conversion) {
            if (conversion.getArguments().size() != 1) return null;
            var operand = conversion.getArguments().get(0);
            var from = operand == null ? null : signedIntegerOwner(operand.getType());
            var to = signedIntegerOwner(conversion.getType());
            if (from == null || to == null || signedIntegerWidth(from) >= signedIntegerWidth(to) ||
                !isNamedCall(conversion, from + ".to" + to.substring("kotlin.".length()), 1))
                return null;
            // Signed widening preserves zero exactly. Narrowing can turn a
            // nonzero value such as 0x1_0000_0000L into zero.
            return operand;
        }

        private static int signedIntegerWidth(String owner) {
            return switch (owner) {
                case "kotlin.Byte" -> 8;
                case "kotlin.Short" -> 16;
                case "kotlin.Int" -> 32;
                case "kotlin.Long" -> 64;
                default -> throw new IllegalArgumentException(owner);
            };
        }

        private static boolean isIncrementedBoundedBits(IrExpression value, IrExpression increment, String owner) {
            if (!(increment instanceof IrConst one) || !(one.getValue() instanceof Number number) ||
                number.longValue() != 1L || !(value instanceof IrCall operation)) return false;
            // AND with a mask containing a clear bit cannot produce -1.
            // Therefore incrementing that result cannot wrap to zero.
            if (isNamedCall(operation, owner + ".and", 2))
                return maskClearsBit(operation.getArguments().get(0)) || maskClearsBit(operation.getArguments().get(1));
            if (!isNamedCall(operation, owner + ".ushr", 2) ||
                !(operation.getArguments().get(1) instanceof IrConst distance) ||
                !(distance.getValue() instanceof Integer amount)) return false;
            // A nonzero masked distance leaves a result in 0..MAX_VALUE.
            // Adding one produces 1..MAX_VALUE or MIN_VALUE, never zero.
            int mask = owner.equals("kotlin.Long") ? 63 : 31;
            return (amount & mask) != 0;
        }

        // Masks contain only bits within the primitive result width. An unset
        // bit in both masks is unknown, including when a variable's value is not tracked.
        private record KnownBits(long ones, long zeros) {
            private static final KnownBits UNKNOWN = new KnownBits(0L, 0L);
        }

        private KnownBits knownIntegerBits(IrExpression expression, String owner) {
            if (expression == null || !owner.equals(signedIntegerOwner(expression.getType())))
                return KnownBits.UNKNOWN;
            int width = signedIntegerWidth(owner);
            long mask = -1L >>> (64 - width);
            if (expression instanceof IrConst constant && constant.getValue() instanceof Number number)
                return new KnownBits(number.longValue() & mask, ~number.longValue() & mask);
            if (!(expression instanceof IrCall call)) return KnownBits.UNKNOWN;

            var args = call.getArguments();
            if (args.size() == 1 && args.get(0) != null) {
                var operand = args.get(0);
                var from = signedIntegerOwner(operand.getType());
                if (from != null && isNamedCall(call, from + ".to" + owner.substring("kotlin.".length()), 1)) {
                    var bits = knownIntegerBits(operand, from);
                    int sourceWidth = signedIntegerWidth(from);
                    if (sourceWidth >= width) return new KnownBits(bits.ones() & mask, bits.zeros() & mask);
                    long extension = mask << sourceWidth & mask;
                    return signExtendedBits(bits, 1L << (sourceWidth - 1), extension);
                }
            }
            if (isNamedCall(call, owner + ".unaryMinus", 1)) {
                // Two's-complement negation preserves the least significant bit.
                var bits = knownIntegerBits(args.get(0), owner);
                return new KnownBits(bits.ones() & 1L, bits.zeros() & 1L);
            }
            if (isNamedCall(call, owner + ".inv", 1)) {
                var bits = knownIntegerBits(args.get(0), owner);
                return new KnownBits(bits.zeros(), bits.ones());
            }
            boolean leftShift = isNamedCall(call, owner + ".shl", 2);
            boolean logicalRight = isNamedCall(call, owner + ".ushr", 2);
            if (leftShift || logicalRight || isNamedCall(call, owner + ".shr", 2)) {
                if (!(args.get(1) instanceof IrConst distance) || !(distance.getValue() instanceof Integer amount))
                    return KnownBits.UNKNOWN;
                int shift = amount & (width - 1);
                var bits = knownIntegerBits(args.get(0), owner);
                if (shift == 0) return bits;
                if (leftShift)
                    return new KnownBits((bits.ones() << shift) & mask, ((bits.zeros() << shift) | ((1L << shift) - 1L)) & mask);
                long extension = mask ^ (mask >>> shift);
                var shifted = new KnownBits(bits.ones() >>> shift, bits.zeros() >>> shift);
                return logicalRight ? new KnownBits(shifted.ones(), shifted.zeros() | extension)
                    : signExtendedBits(shifted, 1L << (width - 1 - shift), extension);
            }

            boolean multiply = isNamedCall(call, owner + ".times", 2);
            boolean addOrSubtract = isNamedCall(call, owner + ".plus", 2) ||
                isNamedCall(call, owner + ".minus", 2);
            boolean and = isNamedCall(call, owner + ".and", 2);
            boolean or = isNamedCall(call, owner + ".or", 2);
            boolean xor = isNamedCall(call, owner + ".xor", 2);
            if (!and && !or && !xor && !multiply && !addOrSubtract) return KnownBits.UNKNOWN;
            var left = knownIntegerBits(args.get(0), owner);
            var right = knownIntegerBits(args.get(1), owner);
            // At bit zero, wrapping multiply is AND and wrapping add/subtract
            // is XOR. Higher bits can carry and remain unknown for those operations.
            if (and || multiply) {
                long resultMask = multiply ? 1L : mask;
                return new KnownBits((left.ones() & right.ones()) & resultMask,
                                     (left.zeros() | right.zeros()) & resultMask);
            }
            if (or) return new KnownBits(left.ones() | right.ones(), left.zeros() & right.zeros());
            long resultMask = addOrSubtract ? 1L : mask;
            return new KnownBits(((left.ones() & right.zeros()) | (left.zeros() & right.ones())) & resultMask,
                                 ((left.ones() & right.ones()) | (left.zeros() & right.zeros())) & resultMask);
        }

        private static KnownBits signExtendedBits(KnownBits bits, long sign, long extension) {
            return new KnownBits((bits.ones() & sign) == 0L ? bits.ones() : bits.ones() | extension,
                                 (bits.zeros() & sign) == 0L ? bits.zeros() : bits.zeros() | extension);
        }

        private static boolean maskClearsBit(IrExpression operand) {
            if (!(operand instanceof IrConst constant)) return false;
            var value = constant.getValue();
            return value instanceof Integer intMask && intMask != -1 ||
                value instanceof Long longMask && longMask != -1L;
        }

        private static boolean isNamedCall(IrCall call, String qualifiedName, int argumentCount) {
            var name = IrUtilsKt.getFqNameWhenAvailable(call.getSymbol());
            return call.getSuperQualifierSymbol() == null && call.getArguments().size() == argumentCount &&
                name != null && name.asString().equals(qualifiedName);
        }

        private IrExpression primitiveEqualityOperand(IrExpression operand) {
            // The equality intrinsic may widen the operand to its nullable Any parameter.
            if (operand instanceof IrTypeOperatorCall conversion &&
                conversion.getOperator() == IrTypeOperator.IMPLICIT_CAST &&
                conversion.getTypeOperand().equals(context.getIrBuiltIns().getAnyNType()))
                return conversion.getArgument();
            return operand;
        }

        private boolean isParameterBooleanGuard(IrExpression guard, List<? extends IrValueDeclaration> parameters,
                                                  Set<IrValueSymbol> nonzero) {
            return isBooleanGuard(guard, parameters, null, symbol -> false, nonzero);
        }

        private boolean isPureBooleanGuard(IrExpression guard, InlineCall enclosingCall) {
            var parameters = enclosingCall.callee().getParameters();
            return isBooleanGuard(guard, parameters, enclosingCall, symbol -> false);
        }

        private boolean isBooleanGuard(IrExpression guard, List<? extends IrValueDeclaration> parameters, InlineCall enclosingCall,
                                       Predicate<IrValueSymbol> provenSubjects) {
            return isBooleanGuard(guard, parameters, enclosingCall, provenSubjects, Set.of());
        }

        private boolean isBooleanGuard(IrExpression guard, List<? extends IrValueDeclaration> parameters, InlineCall enclosingCall,
                                       Predicate<IrValueSymbol> provenSubjects, Set<IrValueSymbol> nonzero) {
            var booleanType = context.getIrBuiltIns().getBooleanType();
            if (!guard.getType().equals(booleanType)) return false;
            if (guard instanceof IrGetValue read)
                return parameters.contains(read.getSymbol().getOwner()) || provenSubjects.test(read.getSymbol());
            if (guard instanceof IrConst constant) return constant.getValue() instanceof Boolean;
            if (guard instanceof IrTypeOperatorCall test && isInstanceTest(test)) {
                return enclosingCall != null && isPureTypeOperand(test.getArgument(), enclosingCall) &&
                    isConcreteTypeTest(test.getTypeOperand(), enclosingCall);
            }

            Predicate<IrExpression> acceptsOperand =
                operand -> isBooleanGuard(operand, parameters, enclosingCall, provenSubjects, nonzero);
            if (guard instanceof IrCall call) return isPrimitiveBooleanCall(call, parameters, acceptsOperand, nonzero);
            if (guard instanceof IrWhen choice) {
                var evaluated = shortCircuitOperand(choice);
                if (evaluated == null) return isPureChoice(choice, acceptsOperand, acceptsOperand);
                var first = choice.getBranches().get(0).getCondition();
                if (!acceptsOperand.test(first)) return false;
                // Only the evaluated edge of a short-circuit expression may
                // use facts from the first operand. Eager Boolean calls do not.
                var evaluatedFacts = new HashSet<>(nonzero);
                collectNonzeroOn(first, choice.getOrigin() == IrStatementOrigin.Companion.getANDAND(), evaluatedFacts);
                return isBooleanGuard(evaluated, parameters, enclosingCall, provenSubjects, evaluatedFacts);
            }
            if (!(guard instanceof IrBlock lowered) || lowered.getOrigin() != IrStatementOrigin.Companion.getWHEN())
                return false;

            // Kotlin lowers a subject-based when to an immutable temporary followed by the choice.
            // Prove the initializer first, then allow reads of that exact value only in this choice.
            var statements = lowered.getStatements();
            if (statements.size() != 2 || !(statements.get(0) instanceof IrVariable subject) ||
                subject.isVar() || !subject.getType().equals(booleanType) || subject.getInitializer() == null ||
                !acceptsOperand.test(subject.getInitializer()) ||
                !(statements.get(1) instanceof IrWhen choice) || choice.getOrigin() != IrStatementOrigin.Companion.getWHEN())
                return false;

            Predicate<IrExpression> acceptsSubjectOperand = operand -> isBooleanGuard(
                operand, parameters, enclosingCall,
                symbol -> symbol == subject.getSymbol() || provenSubjects.test(symbol), nonzero);
            return isPureChoice(choice, acceptsSubjectOperand, acceptsSubjectOperand);
        }

        private boolean isPrimitiveBooleanCall(IrCall call, List<? extends IrValueDeclaration> parameters,
                                                Predicate<IrExpression> acceptsOperand, Set<IrValueSymbol> nonzero) {
            var receiver = call.getDispatchReceiver();
            if (receiver != null) {
                if (isNamedCall(call, "kotlin.Boolean.not", 1)) return acceptsOperand.test(receiver);
                if (isNamedCall(call, "kotlin.Boolean.and", 2) || isNamedCall(call, "kotlin.Boolean.or", 2) ||
                    isNamedCall(call, "kotlin.Boolean.xor", 2)) {
                    // Eager Boolean members evaluate both operands. Prove both
                    // independently and leave the original call in place.
                    var right = call.getArguments().get(1);
                    return right != null && acceptsOperand.test(receiver) && acceptsOperand.test(right);
                }
            }
            var membership = primitiveRangeMembership(call);
            if (membership != null)
                return parameters.contains(membership.subject().getSymbol().getOwner()) &&
                    isPureRangeMembership(membership, parameters, nonzero);
            return isPrimitiveComparisonGuard(call, parameters, acceptsOperand, nonzero);
        }

        private static boolean isPureChoice(IrWhen choice, Predicate<IrExpression> acceptsGuard,
                                            Predicate<IrExpression> acceptsResult) {
            var origin = choice.getOrigin();
            var branches = choice.getBranches();
            if (origin != IrStatementOrigin.Companion.getIF() && origin != IrStatementOrigin.Companion.getWHEN())
                return false;
            if (branches.size() < 2 || !(branches.get(branches.size() - 1) instanceof IrElseBranch)) return false;
            // FIR can flatten an if/else-if chain into one IF with several ordered guards.
            // Require a proof for each guard and result without moving evaluation.
            return branches.stream().allMatch(branch ->
                (branch instanceof IrElseBranch || acceptsGuard.test(branch.getCondition())) &&
                acceptsResult.test(branch.getResult()));
        }

        private static IrExpression shortCircuitOperand(IrWhen choice) {
            var origin = choice.getOrigin();
            boolean and = origin == IrStatementOrigin.Companion.getANDAND();
            if (!and && origin != IrStatementOrigin.Companion.getOROR()) return null;
            var branches = choice.getBranches();
            if (branches.size() != 2 || !(branches.get(1) instanceof IrElseBranch)) return null;
            var skipped = branches.get(and ? 1 : 0).getResult();
            return skipped instanceof IrConst constant && Boolean.valueOf(!and).equals(constant.getValue())
                ? branches.get(and ? 0 : 1).getResult() : null;
        }

        private boolean isPrimitiveComparisonGuard(IrCall call, List<? extends IrValueDeclaration> parameters,
                                                   Predicate<IrExpression> acceptsBooleanOperand, Set<IrValueSymbol> nonzero) {
            var arguments = call.getArguments();
            if (call.getSuperQualifierSymbol() != null || arguments.size() != 2) return false;
            var types = context.getIrBuiltIns();
            var symbol = call.getSymbol();
            boolean equality = symbol == types.getEqeqSymbol();
            boolean nullComparable = equality || symbol == types.getEqeqeqSymbol();
            var left = nullComparable ? primitiveEqualityOperand(arguments.get(0)) : arguments.get(0);
            var right = nullComparable ? primitiveEqualityOperand(arguments.get(1)) : arguments.get(1);
            if (nullComparable && (isPrimitiveNullCheck(left, right, parameters) ||
                                   isPrimitiveNullCheck(right, left, parameters))) return true;
            if (left == null || !(left.getType() instanceof IrSimpleType type)) return false;
            if (equality && type.equals(types.getBooleanType())) {
                return right != null && acceptsBooleanOperand.test(left) && acceptsBooleanOperand.test(right);
            }
            String owner;
            if (type.equals(types.getIntType())) owner = "kotlin.Int";
            else if (type.equals(types.getLongType())) owner = "kotlin.Long";
            else if (equality && type.equals(types.getCharType())) owner = "kotlin.Char";
            else if (!equality && type.equals(types.getFloatType())) owner = "kotlin.Float";
            else if (!equality && type.equals(types.getDoubleType())) owner = "kotlin.Double";
            else return false;

            // Even structural equality is pure only after proving both operands
            // are same-width primitives evaluated without user dispatch. For
            // floating point use only Kotlin's IEEE equality and order intrinsics.
            var classifier = type.getClassifier();
            if (!equality && symbol != types.getIeee754equalsFunByOperandType().get(classifier) &&
                symbol != types.getLessFunByOperandType().get(classifier) &&
                symbol != types.getLessOrEqualFunByOperandType().get(classifier) &&
                symbol != types.getGreaterFunByOperandType().get(classifier) &&
                symbol != types.getGreaterOrEqualFunByOperandType().get(classifier)) return false;
            // K2 lowers Char relations to an Int comparison of Char.compareTo against zero.
            if (!equality && type.equals(types.getIntType()) && left instanceof IrCall comparison &&
                isNamedCall(comparison, "kotlin.Char.compareTo", 2) &&
                right instanceof IrConst zero && Integer.valueOf(0).equals(zero.getValue())) {
                return comparison.getArguments().stream()
                    .allMatch(operand -> isRangeEndpoint(operand, types.getCharType(), "kotlin.Char", parameters, nonzero));
            }
            return isRangeEndpoint(left, type, owner, parameters, nonzero) &&
                isRangeEndpoint(right, type, owner, parameters, nonzero);
        }

        private boolean isPrimitiveNullCheck(IrExpression value, IrExpression nullOperand,
                                             List<? extends IrValueDeclaration> parameters) {
            if (!(nullOperand instanceof IrConst constant) || constant.getValue() != null ||
                !(value instanceof IrGetValue read) || !parameters.contains(read.getSymbol().getOwner()))
                return false;

            // Literal null and a proven nullable built-in read cannot dispatch
            // user equality or evaluate a user-supplied getter.
            var type = read.getType();
            var types = context.getIrBuiltIns();
            return type.equals(IrTypesKt.makeNullable(types.getIntType())) ||
                type.equals(IrTypesKt.makeNullable(types.getLongType())) ||
                type.equals(IrTypesKt.makeNullable(types.getBooleanType())) ||
                type.equals(IrTypesKt.makeNullable(types.getCharType()));
        }

        private boolean invokesCallbackOnce(IrCall invoke, InlineCall owner, IrValueParameter block,
                                            Set<IrValueSymbol> forwarded, Set<IrSimpleFunctionSymbol> activeHelpers,
                                            Set<IrValueSymbol> nonzero) {
            return isDirectBlockInvoke(invoke, owner, block, forwarded, nonzero) ||
                invokesDelegatedBlockOnce(invoke, owner, block, forwarded, activeHelpers, nonzero);
        }

        private boolean invokesDelegatedBlockOnce(IrCall invoke, InlineCall owner, IrValueParameter block,
                                                   Set<IrValueSymbol> forwarded,
                                                   Set<IrSimpleFunctionSymbol> activeHelpers, Set<IrValueSymbol> nonzero) {
            var target = invoke.getSymbol().getOwner();
            var args = invoke.getArguments();
            var parameters = target.getParameters();
            if (!target.isInline() || target.isSuspend() || invoke.getSuperQualifierSymbol() != null ||
                args.isEmpty() || args.size() != parameters.size()) return false;
            // Forward exactly this callback at its resolved position. Other
            // arguments may compute only proven values without invoking it.
            IrValueParameter delegate = null;
            for (int index = 0; index < args.size(); index++) {
                var argument = args.get(index);
                if (argument instanceof IrGetValue read && read.getSymbol() == block.getSymbol()) {
                    var parameter = parameters.get(index);
                    if (delegate != null || !eligibleScriptInlineBlock(parameter)) return false;
                    delegate = parameter;
                } else if (!isPureForwardedValue(argument, owner, block, forwarded, nonzero)) return false;
            }
            return delegate != null && invokesScriptBlockOnce(new InlineCall(invoke, owner), delegate, activeHelpers);
        }

        private boolean isDirectBlockInvoke(IrCall invoke, InlineCall caller, IrValueParameter block,
                                            Set<IrValueSymbol> forwarded, Set<IrValueSymbol> nonzero) {
            if (!(invoke.getDispatchReceiver() instanceof IrGetValue receiver) ||
                receiver.getSymbol() != block.getSymbol()) return false;
            var arguments = invoke.getArguments();
            var name = IrUtilsKt.getFqNameWhenAvailable(invoke.getSymbol());
            if (name == null || !name.asString().equals("kotlin.Function" + (arguments.size() - 1) + ".invoke"))
                return false;
            return arguments.stream().skip(1).allMatch(argument ->
                isPureForwardedValue(argument, caller, block, forwarded, nonzero));
        }

        private static boolean isReceiver(IrParameterKind kind) {
            return kind == IrParameterKind.DispatchReceiver || kind == IrParameterKind.ExtensionReceiver;
        }

        private static int singleOperandReceiver(List<IrValueParameter> parameters) {
            if (parameters.size() == 2 && isReceiver(parameters.get(0).getKind()) &&
                parameters.get(1).getKind() == IrParameterKind.Regular) return 0;
            // A member extension has an implicit dispatch receiver followed by
            // the authored receiver. Neither evaluation may be moved.
            if (parameters.size() == 3 && parameters.get(0).getKind() == IrParameterKind.DispatchReceiver &&
                parameters.get(1).getKind() == IrParameterKind.ExtensionReceiver &&
                parameters.get(2).getKind() == IrParameterKind.Regular) return 1;
            return -1;
        }

        private static boolean isMembershipCall(IrCall call) {
            var origin = call.getOrigin();
            return (origin == IrStatementOrigin.Companion.getIN() ||
                    origin == IrStatementOrigin.Companion.getNOT_IN()) &&
                call.getSymbol().getOwner().getName().asString().equals("contains");
        }

        private static boolean isSelectorCall(IrCall call) {
            return call.getSuperQualifierSymbol() == null &&
                (call.getOrigin() == null || call.getOrigin().getDebugName().equals("GET_PROPERTY"));
        }

        private boolean splitSelector(Site site) {
            return startsSplitOperand(splitOperators.selectors(), site);
        }

        private boolean startsSplitOperand(Map<Integer, Integer> operands, Site site) {
            return operands.getOrDefault(site.line(), -1) == entry.getColumnNumber(site.offset());
        }

        private void instrumentInlineEntry(IrFunctionExpression lambda, IrValueParameter argument,
                                           int callLine, boolean provenInline) {
            var location = site(lambda.getStartOffset());
            if (location == null || location.line() <= callLine ||
                !lines.get(location.line()).startsWith("{", entry.getColumnNumber(location.offset()))) return;
            var function = lambda.getFunction();
            if (!(function.getBody() instanceof IrBlockBody body)) return;

            boolean legacyPrefix = location.prefix().isEmpty() || NAMED.matcher(location.prefix()).matches();
            boolean safeCapture = provenInline && function.getParameters().stream()
                .noneMatch(parameter -> liveScalars.containsKey(parameter.getName()));
            if (!legacyPrefix && (!safeCapture ||
                !authoredInlineArgumentPrefix(location.prefix(), argument.getName().asString()))) return;

            // The original arguments evaluate before the lambda is invoked.
            // Insert the stop into the literal body and read the caller's
            // current scalar values only when their names are unambiguous.
            var enclosingCatchBindings = catchBindings;
            try {
                if (safeCapture && !catchBindings.isEmpty()) {
                    var inherited = new LinkedHashMap<>(catchBindings);
                    for (var parameter : function.getParameters()) inherited.remove(parameter.getName());
                    catchBindings = inherited;
                }
                body.getStatements().add(0, safeCapture ? continuationCall(location) : lineCall(location));
            } finally {
                catchBindings = enclosingCatchBindings;
            }
        }

        private static boolean authoredInlineArgumentPrefix(String prefix, String argumentName) {
            var lexer = new KotlinLexer();
            lexer.start(prefix);
            boolean foundName = false;
            boolean foundEquals = false;
            for (var token = lexer.getTokenType(); token != null; lexer.advance(), token = lexer.getTokenType()) {
                if (KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(token)) continue;
                if (!foundName && token == KtTokens.IDENTIFIER) {
                    var spelling = prefix.substring(lexer.getTokenStart(), lexer.getTokenEnd());
                    if (!spelling.equals(argumentName) && !spelling.equals("`" + argumentName + "`")) return false;
                    foundName = true;
                } else if (foundName && !foundEquals && token == KtTokens.EQ) {
                    foundEquals = true;
                } else {
                    return false;
                }
            }
            return foundName == foundEquals;
        }

        @Override public IrCatch visitCatch(IrCatch expression) {
            var enclosingScalars = liveScalars;
            var enclosingComponents = collectionComponents;
            var name = expression.getCatchParameter().getName();
            var enclosingCatchBindings = catchBindings;
            if (!name.isSpecial()) {
                catchBindings = new LinkedHashMap<>(catchBindings);
                catchBindings.put(name, expression.getCatchParameter());
            }
            var visible = new LinkedHashMap<>(enclosingScalars);
            visible.remove(name);
            liveScalars = visible;
            if (collectionComponents.containsKey(name)) {
                collectionComponents = new LinkedHashMap<>(collectionComponents);
                collectionComponents.remove(name);
            }
            try {
                return super.visitCatch(expression);
            } finally {
                catchBindings = enclosingCatchBindings;
                collectionComponents = enclosingComponents;
                liveScalars = enclosingScalars;
            }
        }

        private boolean sourceBlock(IrBlock block) {
            var start = site(block.getStartOffset());
            return block.getOrigin() == null && start != null &&
                lines.get(start.line()).startsWith("{", entry.getColumnNumber(start.offset()));
        }

        @Override public IrExpression visitBlock(IrBlock expression) {
            restoreIndexedGetterTypes(expression);
            var indexedWriteback = indexedValueWriteback(expression);
            var enclosingScalars = liveScalars;
            var enclosingComponents = collectionComponents;
            var origin = expression.getOrigin();
            var subject = scope == null ? null : whenSubject(expression);
            try {
                if (scope != null && (sourceBlock(expression) || expression == scopedCallbackBlock)) {
                    transformScopedStatements(expression.getStatements(), false);
                } else if (subject != null) {
                    // The initializer sees the caller scope. Only the authored subject
                    // binds a name across the conditions and bodies.
                    if (isArgumentTemporary(subject)) {
                        super.visitBlock(expression);
                        instrumentWhenSubject(expression, subject);
                        instrumentWhenLabels(expression, subject);
                    } else {
                        transformScopedStatements(expression.getStatements(), true, null, expression);
                    }
                } else {
                    var reordered = scope == null ? null : reorderedArgumentCall(expression);
                    if (!transparentDoWhile(expression) && !transparentForConditionalBody(expression) &&
                        !transparentNullChoice(expression) &&
                        reordered == null && !transparentIndexedSetter(expression) &&
                        !transparentPropertyWriteback(expression)) {
                        // Other lowered blocks can introduce bindings with an ambiguous source scope.
                        liveScalars = Map.of();
                        collectionComponents = Map.of();
                    }
                    super.visitBlock(expression);
                    if (reordered != null) instrumentReorderedConditionalArguments(expression, reordered);
                }
            } finally {
                collectionComponents = enclosingComponents;
                liveScalars = enclosingScalars;
            }
            if (scope == null || origin == null) return expression;
            if (origin == IrStatementOrigin.Companion.getFOR_LOOP()) {
                return instrumentForSource(expression);
            } else if (origin == IrStatementOrigin.Companion.getELVIS()) {
                instrumentSplitElvis(expression);
            } else if (INDEXED_UPDATES.contains(origin)) {
                instrumentIndexedUpdate(expression);
                instrumentSplitPropertyUpdate(expression);
                instrumentSplitLocalUpdate(expression);
                if (indexedWriteback != null) refreshIndexedWriteback(indexedWriteback);
            }
            return expression;
        }

        private void instrumentWhenSubject(IrBlock block, IrVariable subject) {
            var header = site(block.getStartOffset());
            var initializer = subject.getInitializer();
            var location = whenSubjectLocation(initializer);
            if (header == null || location == null) return;
            if (!isArgumentTemporary(subject)) {
                var declaration = site(subject.getStartOffset());
                if (declaration == null || location.line() <= declaration.line()) return;
            }
            var tokens = splitOperators.authoredWhenSubjects().get(
                new SourcePosition(header.line(), entry.getColumnNumber(header.offset())));
            var subjectStart = new SourcePosition(location.line(), entry.getColumnNumber(location.offset()));
            if (tokens == null || !tokens.contains(subjectStart)) return;
            // The subject is initialized before any branch compares its value. Wrapping
            // this exact operand leaves the lowering and its single evaluation intact.
            subject.setInitializer(instrument(initializer, location));
        }

        private Site whenSubjectLocation(IrExpression initializer) {
            var ordinary = splitOperandStart(initializer);
            if (ordinary != null || initializer == null) return ordinary;
            var keyword = conditionalKeyword(initializer);
            Site start;
            if ("if".equals(keyword) || "when".equals(keyword)) {
                start = site(initializer.getStartOffset());
                if (start == null || !startsConditionalKeyword(start, keyword)) return null;
            } else {
                start = nullChoiceValueStart(initializer);
                if (start == null) return null;
            }
            return splitOperandLocation(new SourcePosition(start.line(), entry.getColumnNumber(start.offset())));
        }

        private void instrumentWhenLabels(IrBlock block, IrVariable subject) {
            if (frameFunction == null || frameFunction.isInline()) return;
            var owner = site(block.getStartOffset());
            if (owner == null) return;
            var choice = (IrWhen) block.getStatements().get(1);
            for (var branch : choice.getBranches()) {
                if (!(branch instanceof IrElseBranch)) instrumentWhenLabel(branch.getCondition(), subject.getSymbol(), owner);
            }
        }

        private void instrumentWhenLabel(IrExpression guard, IrValueSymbol subject, Site owner) {
            var kinds = IrStatementOrigin.Companion;
            if (guard instanceof IrWhen alternatives &&
                (alternatives.getOrigin() == kinds.getOROR() || alternatives.getOrigin() == kinds.getWHEN_COMMA())) {
                var branches = alternatives.getBranches();
                // Comma alternatives lower to a short-circuit OR. Instrument only
                // actual tests: a successful match must still skip later alternatives.
                if (branches.size() == 2 && branches.get(1) instanceof IrElseBranch &&
                    branches.get(0).getResult() instanceof IrConst matched && Boolean.TRUE.equals(matched.getValue())) {
                    instrumentWhenLabel(branches.get(0).getCondition(), subject, owner);
                    instrumentWhenLabel(branches.get(1).getResult(), subject, owner);
                }
                return;
            }
            if (!(guard instanceof IrCall call)) return;
            var origin = call.getOrigin();
            if (origin == kinds.getNOT_IN() && isNamedCall(call, "kotlin.Boolean.not", 1)) {
                if (!(call.getArguments().get(0) instanceof IrCall membership) || membership.getOrigin() != origin)
                    return;
                call = membership;
            }
            var parameters = call.getSymbol().getOwner().getParameters();
            if (call.getArguments().size() != parameters.size()) return;
            int testIndex;
            int labelIndex;
            if (isMembershipCall(call) && call.getSymbol().getOwner().isOperator()) {
                labelIndex = singleOperandReceiver(parameters);
                if (labelIndex < 0) return;
                testIndex = labelIndex + 1;
            } else if (origin == kinds.getEQEQ() && call.getArguments().size() == 2) {
                var types = context.getIrBuiltIns();
                var type = subject.getOwner().getType();
                var ieeeEquality = type instanceof IrSimpleType simple
                    ? types.getIeee754equalsFunByOperandType().get(simple.getClassifier()) : null;
                if (call.getSymbol() != types.getEqeqSymbol() && call.getSymbol() != ieeeEquality) return;
                testIndex = 0;
                labelIndex = 1;
            } else {
                return;
            }
            // An equality or membership call is a label test only when its
            // tested operand still reads this exact compiler-cached subject.
            var arguments = call.getArguments();
            if (!(primitiveEqualityOperand(arguments.get(testIndex)) instanceof IrGetValue tested) ||
                tested.getSymbol() != subject) return;
            var original = arguments.get(labelIndex);
            var operand = primitiveEqualityOperand(original);
            var location = site(guard.getStartOffset());
            if (operand instanceof IrConst || location == null || location.line() <= owner.line() ||
                !startsSplitOperand(splitOperators.leadingTokens(), location) ||
                operand.getEndOffset() > guard.getEndOffset()) return;
            // Child transformation may already have attached the inner If/Try
            // argument hook. Move that exact hook to the compiler's label group
            // before comparing its value to the cached subject.
            var inner = origin == kinds.getEQEQ() ? continuedWhenLabelValue(operand, location) : null;
            var value = operatorOperandStart(inner == null ? operand : inner);
            if (value == null || location.offset() > value.offset()) return;
            if (inner == null) {
                var label = instrument(original, location);
                var callee = call.getSymbol().getOwner();
                if (isMembershipCall(call) && labelIndex == 1 && isScalarMemberContains(callee) &&
                    privateMemberOperator(callee) != null && !callee.isInline() && !callee.isSuspend() &&
                    callee.getTypeParameters().isEmpty() && !insidePropertyAccessor && !insideMemberOperator &&
                    scope.getScopeOwnerSymbol().getOwner() == frameFunction) {
                    var declaration = site(frameFunction.getStartOffset());
                    // The tested value is already the compiler's cached when subject. Restore
                    // caller locals after the label receiver, then keep that label as the caller line.
                    if (declaration != null) label = preserveMemberArgument(label, declaration, location);
                }
                arguments.set(labelIndex, label);
            } else if (original == operand) {
                arguments.set(labelIndex, instrument(inner, location));
            } else {
                ((IrTypeOperatorCall) original).setArgument(instrument(inner, location));
            }
        }

        private IrExpression continuedWhenLabelValue(IrExpression operand, Site label) {
            if (!(operand instanceof IrBlock wrapped) || wrapped.getOrigin() != null ||
                wrapped.getStatements().size() != 2 ||
                !(wrapped.getStatements().get(1) instanceof IrExpression value) ||
                conditionalKeyword(value) == null || wrapped.getStartOffset() != value.getStartOffset() ||
                label.offset() >= wrapped.getStartOffset() ||
                lines.get(label.line()).charAt(entry.getColumnNumber(label.offset())) != '(') return null;
            var statement = wrapped.getStatements().get(0);
            if (statement instanceof IrWhen gate && gate.getBranches().size() == 1 &&
                gate.getBranches().get(0).getCondition() instanceof IrCall active && active.getSymbol() == activeHook) {
                statement = gate.getBranches().get(0).getResult();
            }
            return statement instanceof IrCall hookCall &&
                (hookCall.getSymbol() == hook || hookCall.getSymbol() == localsHook) ? value : null;
        }

        private static IrVariable whenSubject(IrBlock block) {
            if (block.getOrigin() != IrStatementOrigin.Companion.getWHEN()) return null;
            var statements = block.getStatements();
            if (statements.size() != 2 || !(statements.get(0) instanceof IrVariable subject) ||
                subject.isVar() || subject.getInitializer() == null ||
                !(statements.get(1) instanceof IrWhen choice) || choice.getOrigin() != block.getOrigin())
                return null;
            if (isArgumentTemporary(subject)) return subject;
            return subject.getOrigin() == IrDeclarationOrigin.Companion.getDEFINED() &&
                !subject.getName().isSpecial() ? subject : null;
        }

        private static IrFunctionAccessExpression reorderedArgumentCall(IrBlock block) {
            if (block.getOrigin() != IrStatementOrigin.Companion.getARGUMENTS_REORDERING_FOR_CALL()) return null;
            var statements = block.getStatements();
            int last = statements.size() - 1;
            if (last < 1 || !(statements.get(last) instanceof IrFunctionAccessExpression call)) return null;

            // FIR evaluates authored arguments into these temporary slots in
            // source order. They introduce no names into the caller's scope.
            var temporaries = new HashSet<IrValueSymbol>();
            for (int index = 0; index < last; index++) {
                if (!(statements.get(index) instanceof IrVariable slot) || !isArgumentTemporary(slot) ||
                    slot.isVar() || slot.getInitializer() == null || !temporaries.add(slot.getSymbol())) return null;
            }
            var bound = new HashSet<IrValueSymbol>();
            for (var argument : call.getArguments()) {
                if (argument instanceof IrGetValue read && temporaries.contains(read.getSymbol()) &&
                    !bound.add(read.getSymbol())) return null;
            }
            return bound.equals(temporaries) ? call : null;
        }

        private void instrumentReorderedConditionalArguments(IrBlock block, IrFunctionAccessExpression call) {
            var owner = site(call.getStartOffset());
            var args = call.getArguments();
            var parameters = call.getSymbol().getOwner().getParameters();
            if (owner == null || args.size() != parameters.size()) return;
            var names = new HashMap<IrValueSymbol, String>();
            for (int index = 0; index < args.size(); index++) {
                var parameter = parameters.get(index);
                if (parameter.getKind() == IrParameterKind.Regular && args.get(index) instanceof IrGetValue read)
                    names.put(read.getSymbol(), parameter.getName().asString());
            }
            // The call itself now reads lowered temporaries in parameter order. Instrument their
            // original initializers in the existing source order, keeping the earlier side effects.
            var statements = block.getStatements();
            for (int index = 0; index < statements.size() - 1; index++) {
                if (!(statements.get(index) instanceof IrVariable slot)) continue;
                var name = names.get(slot.getSymbol());
                if (name != null)
                    slot.setInitializer(continuedStructuredArgument(slot.getInitializer(), owner.line(), name));
            }
        }

        private static boolean transparentIndexedSetter(IrBlock block) {
            var origin = block.getOrigin();
            if (origin == null || !INDEXED_UPDATES.contains(origin)) return false;
            var statements = block.getStatements();
            int last = statements.size() - 1;
            if (last < 2 || !(statements.get(last) instanceof IrCall setter) || setter.getOrigin() != origin ||
                !setter.getSymbol().getOwner().isOperator() ||
                !setter.getSymbol().getOwner().getName().asString().equals("set")) return false;
            int receiverIndex = updateReceiverIndex(setter);
            var arguments = setter.getArguments();
            if (receiverIndex < 0 || arguments.size() != receiverIndex + statements.size()) return false;
            for (int index = 0; index < last; index++) {
                if (!(statements.get(index) instanceof IrVariable temporary) || !isArgumentTemporary(temporary) ||
                    temporary.isVar() || temporary.getInitializer() == null ||
                    !(arguments.get(receiverIndex + index) instanceof IrGetValue read) ||
                    read.getSymbol() != temporary.getSymbol()) return false;
                var name = temporary.getName().asString();
                if (index == 0 ? !name.equals("<array>") : !INDEX_TEMPORARY.matcher(name).matches()) return false;
            }
            // Native still evaluates every cached receiver, index and get/set argument.
            // This lowered block introduces no name that can shadow a caller local.
            return true;
        }

        // K2 can leave the synthetic get untyped. Native needs every type slot
        // before inlining a reified getter. Only use the original cached scalar
        // indices, corroborated by the resolved set, never its parameter order.
        private void restoreIndexedGetterTypes(IrBlock block) {
            if (!transparentIndexedSetter(block)) return;
            int last = block.getStatements().size() - 1;
            var setter = (IrCall) block.getStatements().get(last);
            var writer = setter.getSymbol().getOwner();
            var args = setter.getArguments();
            if (updateReceiverIndex(setter) != 0 || !supportedIndexedAccessor(setter) ||
                !(args.get(last) instanceof IrCall op) || op.getOrigin() != block.getOrigin()) return;
            int receiver = updateReceiverIndex(op);
            if (receiver < 0 || !(op.getArguments().get(receiver) instanceof IrCall getter) ||
                getter.getOrigin() != block.getOrigin() || updateReceiverIndex(getter) != 0 ||
                getter.getArguments().size() != last) return;
            var reader = getter.getSymbol().getOwner();
            if (reader.getParent() != writer.getParent() || !reader.isOperator() ||
                !reader.getName().asString().equals("get") || !reader.isInline() ||
                reader.getTypeParameters().stream().noneMatch(t -> t.isReified()) ||
                !getter.getTypeArguments().contains(null) || !supportedIndexedAccessor(getter)) return;
            var types = new java.util.HashMap<Integer, IrType>();
            for (int i = 0; i < last; i++) {
                if (!(getter.getArguments().get(i) instanceof IrGetValue read) ||
                    !(args.get(i) instanceof IrGetValue used) || read.getSymbol() != used.getSymbol()) return;
                if (i == 0) continue;
                var type = read.getType();
                if (!isDebuggerScalar(type)) return;
                var target = writer.getParameters().get(i).getType();
                var declared = reader.getParameters().get(i).getType();
                boolean nullable = !IrTypesKt.makeNotNull(type).equals(type);
                if (nullable) {
                    // For J? with a non-null bound, nullability belongs to the parameter
                    // use, not the reified type argument. Require this on both sides.
                    type = IrTypesKt.makeNotNull(type);
                    String bound = type.equals(context.getIrBuiltIns().getStringType())
                        ? "kotlin.CharSequence" : "kotlin.Number";
                    if (!nullableIndexWithBound(declared, bound) || !nullableIndexWithBound(target, bound)) return;
                }
                if (target instanceof IrSimpleType st && st.getClassifier() instanceof IrTypeParameterSymbol symbol) {
                    int slot = writer.getTypeParameters().indexOf(symbol.getOwner());
                    if (slot < 0 || slot >= setter.getTypeArguments().size()) return;
                    target = setter.getTypeArguments().get(slot);
                }
                if (!type.equals(target)) return;
                if (declared instanceof IrSimpleType st && st.getClassifier() instanceof IrTypeParameterSymbol symbol) {
                    int slot = reader.getTypeParameters().indexOf(symbol.getOwner());
                    if (slot < 0 || (!nullable && st.getNullability() == org.jetbrains.kotlin.ir.types.SimpleTypeNullability.MARKED_NULLABLE)) return;
                    var existing = getter.getTypeArguments().get(slot);
                    if (existing != null && !type.equals(existing)) return;
                    var previous = types.putIfAbsent(slot, type);
                    if (previous != null && !type.equals(previous)) return;
                }
            }
            if (types.size() != reader.getTypeParameters().size()) return;
            types.forEach((slot, type) -> {
                if (getter.getTypeArguments().get(slot) == null) getter.getTypeArguments().set(slot, type);
            });
        }

        private static boolean nullableIndexWithBound(IrType declared, String bound) {
            if (!(declared instanceof IrSimpleType st) ||
                st.getNullability() != org.jetbrains.kotlin.ir.types.SimpleTypeNullability.MARKED_NULLABLE ||
                !(st.getClassifier() instanceof IrTypeParameterSymbol symbol)) return false;
            var bounds = symbol.getOwner().getSuperTypes();
            if (bounds.isEmpty() || bounds.size() > 2) return false;
            // A where clause may list the two constraints in either order.
            // Accept only the same type parameter in Comparable<T>, never a star,
            // a different index parameter or an unrelated comparable type.
            var self = IrTypesKt.getDefaultType(symbol.getOwner());
            boolean primary = false;
            boolean comparable = false;
            for (var constraint : bounds) {
                if (!IrTypesKt.makeNotNull(constraint).equals(constraint)) return false;
                if (!primary && hasTypeArguments(constraint, bound)) {
                    primary = true;
                } else if (!comparable && hasTypeArguments(constraint, "kotlin.Comparable", self)) {
                    comparable = true;
                } else {
                    return false;
                }
            }
            return primary;
        }

        private boolean supportedIndexedAccessor(IrCall call) {
            var accessor = call.getSymbol().getOwner();
            if (accessor.isSuspend()) return false;
            // The snapshot wraps the already-resolved value argument before inlining.
            // Only scalar indices and a proven script value pass through this path.
            if (!accessor.isInline()) return true;
            if (accessor.getModality() != Modality.FINAL) return false;
            var typeParameters = accessor.getTypeParameters();
            var actualTypes = call.getTypeArguments();
            if (actualTypes.size() != typeParameters.size()) return false;
            var parameters = accessor.getParameters();
            int end = parameters.size() - (accessor.getName().asString().equals("set") ? 1 : 0);
            // Resolve only direct method type parameters. The cached index IR is
            // never re-evaluated, including when one parameter serves several slots.
            var resolved = new java.util.HashMap<Integer, IrType>();
            for (int i = 1; i < end; i++) {
                var declared = parameters.get(i).getType();
                if (isDebuggerScalar(declared)) continue;
                if (!(declared instanceof IrSimpleType simple) ||
                    !(simple.getClassifier() instanceof IrTypeParameterSymbol parameter)) return false;
                int slot = typeParameters.indexOf(parameter.getOwner());
                if (slot < 0 || !(call.getArguments().get(i) instanceof IrGetValue index)) return false;
                // K2 can omit type arguments on the synthetic get. In that case
                // require the same scalar IR type for every use of this slot.
                var cached = index.getType();
                var actual = actualTypes.get(slot);
                if (!isDebuggerScalar(cached) || (actual != null &&
                    !IrTypesKt.makeNotNull(actual).equals(IrTypesKt.makeNotNull(cached)))) return false;
                var previous = resolved.putIfAbsent(slot, cached);
                if (previous != null && !previous.equals(cached)) return false;
            }
            return resolved.size() == typeParameters.size();
        }

        private IrCall indexedValueWriteback(IrBlock block) {
            var origin = block.getOrigin();
            if (frameFunction == null || frameFunction.isInline() || scope == null || insidePropertyAccessor ||
                insideMemberOperator || scope.getScopeOwnerSymbol().getOwner() != frameFunction ||
                liveScalars.isEmpty() || origin == null || !transparentIndexedSetter(block)) return null;
            // transparentIndexedSetter proves that every cached subscript is forwarded to set.
            // Require the same ordered symbols in get, leaving the last set argument for the result.
            int valueSlot = block.getStatements().size() - 1;
            var setter = (IrCall) block.getStatements().get(valueSlot);
            var writer = setter.getSymbol().getOwner();
            var args = setter.getArguments();
            if (updateReceiverIndex(setter) != 0 || !writer.getReturnType().equals(context.getIrBuiltIns().getUnitType()) ||
                !supportedIndexedAccessor(setter) ||
                !(args.get(valueSlot) instanceof IrCall operation) || operation.getOrigin() != origin) return null;
            var arithmetic = operation.getSymbol().getOwner();
            var operands = operation.getArguments();
            if (!isScriptValueArithmetic(arithmetic) ||
                VALUE_ARITHMETIC.get(arithmetic.getName().asString()).update() != origin ||
                privateMemberOperator(arithmetic) == null || arithmetic.isInline() || arithmetic.isSuspend() ||
                operands.size() != 3 ||
                !(operands.get(1) instanceof IrCall getter) || getter.getOrigin() != origin ||
                updateReceiverIndex(getter) != 0 || getter.getArguments().size() != valueSlot) return null;
            var reader = getter.getSymbol().getOwner();
            var file = IrUtilsKt.getFileOrNull(frameFunction);
            if (file == null || IrUtilsKt.getFileOrNull(writer) != file || IrUtilsKt.getFileOrNull(reader) != file ||
                reader.getParent() != writer.getParent() || !reader.isOperator() ||
                !reader.getName().asString().equals("get") || !supportedIndexedAccessor(getter)) return null;
            for (int index = 0; index < valueSlot; index++) {
                if (!(getter.getArguments().get(index) instanceof IrGetValue read) ||
                    !(args.get(index) instanceof IrGetValue used) || read.getSymbol() != used.getSymbol()) return null;
            }
            var right = operands.get(2);
            return right != null && splitOperandSite(operatorOperandStart(right), origin, getter.getEndOffset()) != null
                ? setter : null;
        }

        private void refreshIndexedWriteback(IrCall setter) {
            var declaration = site(frameFunction.getStartOffset());
            if (declaration == null) return;
            int valueSlot = setter.getArguments().size() - 1;
            var value = setter.getArguments().get(valueSlot);
            var types = context.getIrBuiltIns();
            int o = value.getStartOffset();
            int end = value.getEndOffset();
            var fields = new ArrayList<IrVarargElement>();
            for (var variable : liveScalars.values()) {
                if (variable.getInitializer() == null ||
                    variable.getParent() != frameFunction || !isAuthoredLocal(variable.getSymbol()) ||
                    hiddenInlineBindings.contains(variable.getName()) ||
                    !variable.getType().equals(IrTypesKt.makeNotNull(variable.getType()))) continue;
                fields.add(IrConstImpl.Companion.string(o, o, types.getStringType(), variable.getName().asString()));
                var read = BuildersKt.IrGetValueImpl(o, o, variable.getType(), variable.getSymbol(), null);
                fields.add(BuildersKt.IrTypeOperatorCallImpl(o, o, types.getAnyNType(),
                    IrTypeOperator.IMPLICIT_CAST, types.getAnyNType(), read));
            }
            if (fields.isEmpty()) return;
            var refresh = BuildersKt.IrCallImpl(o, o, types.getUnitType(), refreshWriteback, 0, null, null);
            setFrameIdentityArguments(refresh, frameFunction, declaration);
            var arrayType = refreshWriteback.getOwner().getParameters().get(3).getType();
            refresh.getArguments().set(3, BuildersKt.IrVarargImpl(o, o, arrayType, types.getAnyNType(), fields));
            var active = BuildersKt.IrCallImpl(o, o, types.getBooleanType(), activeHook, 0, null, null);
            var whenActive = BuildersKt.IrWhenImpl(o, o, types.getUnitType(), IrStatementOrigin.Companion.getIF(),
                List.of(BuildersKt.IrBranchImpl(o, o, active, refresh)));
            // The getter, RHS and resolved arithmetic call all complete first. Existing break/step hooks
            // decide whether to stop inside set; this update only replaces caller scalar values.
            var evaluated = scope.createTemporaryVariable(value, "writebackValue", false,
                IrDeclarationOrigin.Companion.getIR_TEMPORARY_VARIABLE(), value.getType(), o, end, false);
            var result = BuildersKt.IrGetValueImpl(o, end, evaluated.getSymbol(), null);
            setter.getArguments().set(valueSlot, BuildersKt.IrBlockImpl(o, end, value.getType(), null,
                List.of(evaluated, whenActive, result)));
        }

        private static boolean transparentPropertyWriteback(IrBlock block) {
            var origin = block.getOrigin();
            var statements = block.getStatements();
            if (origin == null || !INDEXED_UPDATES.contains(origin) || statements.size() != 2 ||
                !(statements.get(0) instanceof IrVariable receiver) || !isArgumentTemporary(receiver) ||
                !receiver.getName().asString().equals("<receiver>") || receiver.isVar() ||
                receiver.getInitializer() == null || !(statements.get(1) instanceof IrCall setter) ||
                setter.getOrigin() != origin || !usesUpdateReceiver(setter, receiver)) return false;
            var property = setter.getSymbol().getOwner().getCorrespondingPropertySymbol();
            if (property == null || !property.isBound() || property.getOwner().getSetter() != setter.getSymbol().getOwner())
                return false;
            var arguments = setter.getArguments();
            if (!(arguments.get(arguments.size() - 1) instanceof IrCall operation) ||
                operation.getOrigin() != origin || !operation.getSymbol().getOwner().isOperator()) return false;
            int operandReceiver = singleOperandReceiver(operation.getSymbol().getOwner().getParameters());
            if (operandReceiver < 0 || operation.getArguments().size() != operandReceiver + 2 ||
                !(operation.getArguments().get(operandReceiver) instanceof IrCall getter) ||
                getter.getSymbol().getOwner() != property.getOwner().getGetter()) return false;
            // Only the compiler's cached receiver enters this block. Nothing
            // in this direct getter/operator/setter lowering can shadow a local.
            return usesUpdateReceiver(getter, receiver);
        }

        private boolean transparentNullChoice(IrBlock block) {
            var origin = block.getOrigin();
            boolean safeCall = origin == IrStatementOrigin.Companion.getSAFE_CALL();
            if (!safeCall && origin != IrStatementOrigin.Companion.getELVIS()) return false;
            var statements = block.getStatements();
            if (statements.size() != 2 || !(statements.get(0) instanceof IrVariable subject) ||
                !isArgumentTemporary(subject) || subject.isVar() || subject.getInitializer() == null ||
                !(statements.get(1) instanceof IrWhen selection)) return false;
            var branches = selection.getBranches();
            if (branches.size() != 2 || !(branches.get(1) instanceof IrElseBranch) ||
                !(branches.get(0).getCondition() instanceof IrCall test) ||
                test.getSymbol() != context.getIrBuiltIns().getEqeqSymbol() || test.getArguments().size() != 2 ||
                !(test.getArguments().get(0) instanceof IrGetValue read) || read.getSymbol() != subject.getSymbol() ||
                !isNullConstant(test.getArguments().get(1))) return false;

            // This wrapper introduces only its compiler temporary. Its arms
            // therefore share the authored caller scope across the null test.
            if (safeCall) return isNullConstant(branches.get(0).getResult());
            return branches.get(1).getResult() instanceof IrGetValue cached &&
                cached.getSymbol() == subject.getSymbol();
        }

        private static boolean isNullConstant(IrExpression expression) {
            return expression instanceof IrConst constant && constant.getValue() == null;
        }

        private boolean transparentDoWhile(IrBlock block) {
            if (block.getOrigin() != null || block.getStatements().size() != 1 ||
                !(block.getStatements().get(0) instanceof IrDoWhileLoop loop) ||
                loop.getOrigin() != IrStatementOrigin.Companion.getDO_WHILE_LOOP()) return false;
            return hasSafeTailScope(loop) || hasUnbracedDoScope(loop, site(loop.getStartOffset()));
        }

        private boolean hasUnbracedDoScope(IrDoWhileLoop loop, Site owner) {
            // The single resolved conditional has no declarations that enter the tail's
            // scope. Declaring a name inside an arm cannot shadow a caller local here.
            return owner != null && loop.getOrigin() == IrStatementOrigin.Companion.getDO_WHILE_LOOP() &&
                unbracedConditionalLoopSite(loop.getBody(), owner.line()) != null;
        }

        private boolean transparentForConditionalBody(IrBlock block) {
            var statements = block.getStatements();
            if (block.getOrigin() != IrStatementOrigin.Companion.getFOR_LOOP() || statements.size() != 2 ||
                !(statements.get(0) instanceof IrVariable iterator) ||
                iterator.getOrigin() != IrDeclarationOrigin.Companion.getFOR_LOOP_ITERATOR() ||
                !(statements.get(1) instanceof IrLoop loop)) return false;
            int index = forBodyIndex(loop);
            var owner = site(loop.getStartOffset());
            return index >= 0 && owner != null &&
                unbracedConditionalLoopSite((IrExpression) ((IrBlock) loop.getBody()).getStatements().get(index),
                    owner.line()) != null;
        }

        private boolean hasSafeTailScope(IrDoWhileLoop loop) {
            if (scope == null || loop.getOrigin() != IrStatementOrigin.Companion.getDO_WHILE_LOOP() ||
                !(loop.getBody() instanceof IrComposite body)) return false;
            var statements = body.getStatements();
            int remaining = 0;
            for (var statement : statements) {
                if (!(statement instanceof IrDeclaration declaration)) continue;
                if (!(declaration instanceof IrVariable local) || local.getName().isSpecial() ||
                    local.getOrigin() != IrDeclarationOrigin.Companion.getDEFINED() ||
                    local.getInitializer() == null && !refreshableScalar(local, true)) return false;
                remaining++;
            }
            if (remaining == 0) return true;

            class TailContinueSearch extends IrVisitor<Unit, Void> {
                boolean found;

                @Override public Unit visitElement(IrElement node, Void unused) {
                    if (!found) node.acceptChildren(this, null);
                    return Unit.INSTANCE;
                }

                @Override public Unit visitContinue(IrContinue jump, Void unused) {
                    found |= jump.getLoop() == loop;
                    return Unit.INSTANCE;
                }
            }
            var search = new TailContinueSearch();
            var uninitialized = new ArrayList<IrVariable>();
            for (var statement : statements) {
                // A target-loop continue in this prefix may bypass a value, even
                // if the statement would definitely assign it on normal exit.
                statement.accept(search, null);
                if (search.found) return false;
                if (statement instanceof IrVariable local) {
                    if (local.getInitializer() == null) uninitialized.add(local);
                    else remaining--;
                } else {
                    int before = uninitialized.size();
                    uninitialized.removeIf(variable -> assignsOnFallthrough(statement, variable));
                    remaining -= before - uninitialized.size();
                }
                if (remaining == 0) return true;
            }
            return false;
        }

        private IrExpression instrumentForSource(IrBlock loop) {
            var statements = loop.getStatements();
            if (statements.size() != 2 || !(statements.get(0) instanceof IrVariable iterator) ||
                iterator.getOrigin() != IrDeclarationOrigin.Companion.getFOR_LOOP_ITERATOR() ||
                !(iterator.getInitializer() instanceof IrCall call) ||
                !call.getSymbol().getOwner().getName().asString().equals("iterator") ||
                call.getArguments().size() != 1 ||
                !isReceiver(call.getSymbol().getOwner().getParameters().get(0).getKind())) return loop;
            var owner = site(loop.getStartOffset());
            if (owner == null) return loop;
            var source = call.getArguments().get(0);
            var location = expressionSite(source);
            if (location == null || !location.prefix().isEmpty())
                location = conditionalValueOnLaterLine(source, owner.line());
            if (location == null) {
                var start = nullChoiceValueStart(source);
                if (start != null && conditionalArgumentPrefix(start.prefix(), ""))
                    location = splitOperandLocation(new SourcePosition(start.line(), entry.getColumnNumber(start.offset())));
            }
            if (location == null || location.line() <= owner.line()) return loop;
            // The source expression is the first evaluation of this lowered loop. Wrap the intact
            // block so Native still sees the original iterator and range shapes for lowering.
            return instrument(loop, location);
        }

        private void instrumentIndexedUpdate(IrBlock expression) {
            var statements = expression.getStatements();
            if (statements.isEmpty() || !(statements.get(0) instanceof IrVariable receiver) ||
                !isArgumentTemporary(receiver) || !receiver.getName().asString().equals("<array>")) return;
            var opening = site(receiver.getStartOffset());
            if (opening == null) return;
            for (int index = 1; index < statements.size(); index++) {
                if (!(statements.get(index) instanceof IrVariable operand) || !isArgumentTemporary(operand) ||
                    !INDEX_TEMPORARY.matcher(operand.getName().asString()).matches()) break;
                var initializer = operand.getInitializer();
                var location = groupedIndexLocation(receiver.getInitializer(), initializer);
                if (location == null) {
                    location = expressionSite(initializer);
                    if (location == null || location.line() <= opening.line() ||
                        !splitOperators.trailingIndexOpeners().contains(opening.line()) ||
                        !startsSplitOperand(splitOperators.leadingTokens(), location)) continue;
                }
                // Native reuses each index for get and set. Match the first nontrivia
                // source token and instrument only the original initializer.
                operand.setInitializer(instrument(initializer, location));
            }
        }

        private void instrumentSplitLocalUpdate(IrBlock expression) {
            var origin = expression.getOrigin();
            var kinds = IrStatementOrigin.Companion;
            if (frameFunction == null || frameFunction.isInline() ||
                (origin != kinds.getPREFIX_INCR() && origin != kinds.getPREFIX_DECR())) return;
            var statements = expression.getStatements();
            if (statements.size() != 2 || !(statements.get(0) instanceof IrSetValue write) ||
                write.getOrigin() != origin || !(write.getSymbol().getOwner() instanceof IrVariable local) ||
                !local.isVar() || local.getOrigin() != IrDeclarationOrigin.Companion.getDEFINED() ||
                !(statements.get(1) instanceof IrGetValue result) || result.getSymbol() != write.getSymbol() ||
                !(write.getValue() instanceof IrCall operation) || operation.getOrigin() != origin) return;

            var function = operation.getSymbol().getOwner();
            String name = origin == kinds.getPREFIX_INCR() ? "inc" : "dec";
            if (!function.isOperator() || !function.getName().asString().equals(name)) return;
            int index = updateReceiverIndex(operation);
            if (index < 0 || !(operation.getArguments().get(index) instanceof IrGetValue read) ||
                read.getSymbol() != write.getSymbol() || read.getOrigin() != origin) return;
            var proof = splitOperandToken(read);
            if (proof == null || proof.origin() != origin) return;
            var location = splitOperandLocation(proof.operand());
            // Stop before the real operand read; the writeback and synthetic result read stay in place.
            if (location != null) operation.getArguments().set(index, instrument(read, location));
        }

        private void instrumentSplitPropertyUpdate(IrBlock expression) {
            var origin = expression.getOrigin();
            boolean prefix = origin == IrStatementOrigin.Companion.getPREFIX_INCR() ||
                             origin == IrStatementOrigin.Companion.getPREFIX_DECR();
            boolean postfix = origin == IrStatementOrigin.Companion.getPOSTFIX_INCR() ||
                              origin == IrStatementOrigin.Companion.getPOSTFIX_DECR();
            if (!prefix && !postfix) return;
            var statements = expression.getStatements();
            if (statements.size() != (prefix ? 3 : 4) ||
                !(statements.get(0) instanceof IrVariable receiver) || !isArgumentTemporary(receiver) ||
                !receiver.getName().asString().equals("<receiver>") ||
                !(statements.get(prefix ? 1 : 2) instanceof IrCall setter) || setter.getOrigin() != origin)
                return;

            var setterArguments = setter.getArguments();
            if (setterArguments.isEmpty() ||
                !(setterArguments.get(setterArguments.size() - 1) instanceof IrCall operation) ||
                operation.getOrigin() != origin) return;
            int operandIndex = updateReceiverIndex(operation);
            if (operandIndex < 0) return;
            var operand = operation.getArguments().get(operandIndex);
            IrCall getter;
            IrVariable oldValue = null;
            if (prefix) {
                if (!(operand instanceof IrCall read)) return;
                getter = read;
            } else {
                if (!(statements.get(1) instanceof IrVariable temporary) || !isArgumentTemporary(temporary) ||
                    !(temporary.getInitializer() instanceof IrCall read) ||
                    !(operand instanceof IrGetValue cached) || cached.getSymbol() != temporary.getSymbol()) return;
                getter = read;
                oldValue = temporary;
            }
            var property = getter.getSymbol().getOwner().getCorrespondingPropertySymbol();
            if (getter.getOrigin() != origin || property == null || !property.isBound() ||
                property.getOwner().getGetter() != getter.getSymbol().getOwner() ||
                property.getOwner().getSetter() != setter.getSymbol().getOwner() ||
                !usesUpdateReceiver(getter, receiver) || !usesUpdateReceiver(setter, receiver)) return;
            var location = site(getter.getStartOffset());
            if (location == null || !splitSelector(location)) return;

            // Keep the cached owner, first getter, update call, setter and any
            // result getter in their original positions. A prefix result getter
            // shares the selector offset but must not stop again.
            var instrumented = instrument(getter, location);
            if (oldValue == null) operation.getArguments().set(operandIndex, instrumented);
            else oldValue.setInitializer(instrumented);
        }

        private static boolean usesUpdateReceiver(IrCall access, IrVariable receiver) {
            int index = updateReceiverIndex(access);
            return index >= 0 && access.getArguments().get(index) instanceof IrGetValue read &&
                read.getSymbol() == receiver.getSymbol();
        }

        private static int updateReceiverIndex(IrCall call) {
            var parameters = call.getSymbol().getOwner().getParameters();
            if (parameters.size() != call.getArguments().size()) return -1;
            for (int index = parameters.size() - 1; index >= 0; index--)
                if (isReceiver(parameters.get(index).getKind())) return index;
            return -1;
        }

        private void instrumentSplitElvis(IrBlock expression) {
            var statements = expression.getStatements();
            if (statements.size() != 2 || !(statements.get(0) instanceof IrVariable subject) ||
                !isArgumentTemporary(subject) || !(statements.get(1) instanceof IrWhen when)) return;
            var branches = when.getBranches();
            if (branches.size() != 2 || !(branches.get(1) instanceof IrElseBranch) ||
                !(branches.get(1).getResult() instanceof IrGetValue cached) ||
                cached.getSymbol() != subject.getSymbol()) return;
            // The null branch alone evaluates the fallback. Only add a line when the source has
            // a split operator before the operand; the same-line case is already handled.
            var fallback = branches.get(0);
            var result = fallback.getResult();
            var owner = site(expression.getStartOffset());
            if (owner == null) return;
            if (transparentNullChoice(expression)) {
                var location = splitOperandSite(elvisOperandStart(result), IrStatementOrigin.Companion.getELVIS(),
                    subject.getInitializer().getEndOffset());
                if (location != null && location.line() > owner.line()) {
                    fallback.setResult(instrument(result, location));
                    return;
                }
            }
            var location = expressionSite(result);
            if (location != null && location.line() > owner.line() &&
                startsSplitOperand(splitOperators.elvisFallbacks(), location))
                fallback.setResult(instrument(result, location));
        }

        private Site elvisOperandStart(IrExpression result) {
            if (result instanceof IrWhen condition && condition.getOrigin() == IrStatementOrigin.Companion.getIF() ||
                result instanceof IrBlock block && transparentNullChoice(block)) {
                // Match the source start of the intact conditional or nested null choice,
                // keeping all branches and short circuits inside the single fallback.
                var location = site(result.getStartOffset());
                return location == null || splitOperators.statementHookLines().get(location.line())
                    ? null : location;
            }
            return operatorOperandStart(result);
        }

        @Override public IrStatement visitVariable(IrVariable variable) {
            super.visitVariable(variable);
            if (scope == null) return variable;
            var initializer = variable.getInitializer();
            if (isArgumentTemporary(variable)) {
                // FIR emits a temporary to preserve source order for reordered named arguments.
                var site = expressionSite(initializer);
                var destructuring = destructuringSite(variable);
                if (destructuring != null) {
                    var value = continued(initializer, destructuring.line(), false);
                    if (value == initializer)
                        value = instrumentSplitOperand(initializer, IrStatementOrigin.Companion.getEQ(), destructuring.offset());
                    variable.setInitializer(value);
                } else if (site != null && NAMED.matcher(site.prefix()).matches()) {
                    variable.setInitializer(instrument(initializer, site));
                }
            } else if (!variable.getOrigin().isSynthetic() &&
                       variable.getOrigin() != IrDeclarationOrigin.Companion.getFOR_LOOP_ITERATOR() &&
                       !isForLoopVariable(variable)) {
                // FIR gives the generated iterator and next() the iterable's source span.
                // Only the enclosing FOR_LOOP may use that span as a source breakpoint.
                var owner = site(variable.getStartOffset());
                if (owner != null && initializer instanceof IrCall call &&
                    call.getOrigin() instanceof IrStatementOrigin.COMPONENT_N) {
                    // FIR assigns componentN the binding's source span. Anchor it to the original
                    // destructuring temporary, which was already evaluated before the component call.
                    var receiver = call.getArguments().size() == 1 ? call.getArguments().get(0) : null;
                    if (receiver instanceof IrGetValue get && get.getSymbol().getOwner() instanceof IrVariable temp) {
                        var destructuring = destructuringSite(temp);
                        if (destructuring != null)
                            variable.setInitializer(continuedDestructuringComponent(call, owner, destructuring));
                    }
                } else if (owner != null) {
                    var value = continued(initializer, owner.line(), false);
                    if (value == initializer)
                        value = continuedStructuredAssignment(initializer, owner);
                    variable.setInitializer(value);
                }
            }
            return variable;
        }

        private IrExpression continuedDestructuringComponent(IrCall component, Site binding, Site header) {
            var value = continued(component, header.line(), false);
            if (value != component || binding.line() <= header.line() ||
                component.getStartOffset() != binding.offset() ||
                !startsSplitOperand(splitOperators.leadingTokens(), binding) ||
                splitOperators.statementHookLines().get(binding.line())) return value;
            return instrument(component, binding);
        }

        private Site destructuringSite(IrVariable variable) {
            if (!isArgumentTemporary(variable) || !variable.getName().asString().equals("<destruct>")) return null;
            var site = site(variable.getStartOffset());
            if (site == null) return null;
            var position = new SourcePosition(site.line(), entry.getColumnNumber(site.offset()));
            return splitOperators.destructuringHeaders().contains(position) ? site : null;
        }

        @Override public IrExpression visitStringConcatenation(IrStringConcatenation expression) {
            super.visitStringConcatenation(expression);
            var template = stringTemplateSite(expression);
            if (scope == null || template == null) return expression;
            var args = expression.getArguments();
            var stoppedLines = new HashSet<Integer>();
            IrExpression previous = null;
            for (int index = 0; index < args.size(); index++) {
                var arg = args.get(index);
                var operand = splitConcatenatedTemplate(previous, arg);
                if (operand == null) operand = authoredTemplateOperand(arg, template);
                if (operand != null && stoppedLines.add(operand.line())) args.set(index, instrument(arg, operand));
                previous = arg;
            }
            return expression;
        }

        private Site splitConcatenatedTemplate(IrExpression left, IrExpression right) {
            if (!isStringConcatenationPart(left) || !isStringConcatenationPart(right)) return null;
            var operand = splitOperandStart(right);
            var proof = splitOperandToken(operand);
            var leftEnd = site(left.getEndOffset());
            // FIR folds String.plus into adjacent templates and string literals. Match the
            // authored '+' and exact preceding argument end before evaluating the RHS.
            if (proof == null || leftEnd == null ||
                !new SourcePosition(leftEnd.line(), entry.getColumnNumber(leftEnd.offset())).equals(proof.leftEnd()))
                return null;
            return splitOperandSite(operand, IrStatementOrigin.Companion.getPLUS(), left.getEndOffset());
        }

        private static boolean isStringConcatenationPart(IrExpression value) {
            return value instanceof IrStringConcatenation ||
                value instanceof IrConst literal && literal.getValue() instanceof String;
        }

        private Site authoredTemplateOperand(IrExpression argument, Site template) {
            // Literal text shares offsets with interpolation boundaries. Match only a
            // nonconstant IR operand with the lexer's first token in an authored template entry.
            if (argument instanceof IrConst) return null;
            if (argument instanceof IrClassReference || argument instanceof IrGetClass)
                return classLiteralTemplateOperand(argument, template);
            if (argument instanceof IrGetObjectValue object)
                return namedValueTemplateOperand(argument, template, object.getSymbol().getOwner().getName().asString());
            if (argument instanceof IrGetEnumValue entry)
                return namedValueTemplateOperand(argument, template, entry.getSymbol().getOwner().getName().asString());
            var location = templateOperandLocation(expressionSite(argument), template);
            return location != null ? location : templateOperandLocation(structuredValueStart(argument), template);
        }

        private Site classLiteralTemplateOperand(IrExpression argument, Site template) {
            var start = site(argument.getStartOffset());
            if (start == null || splitOperators.statementHookLines().get(start.line())) return null;
            var location = templateOperandLocation(start, template);
            if (location == null) return null;
            var span = sourceSpan(start, site(argument.getEndOffset()));
            if (span == null) return null;
            // Native can make class references from other IR. The source itself must end in
            // the class-literal operator before we add a stop to this template argument.
            var lexer = new KotlinLexer();
            lexer.start(span);
            IElementType previous = null;
            IElementType last = null;
            for (var token = lexer.getTokenType(); token != null; lexer.advance(), token = lexer.getTokenType()) {
                if (KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(token)) continue;
                previous = last;
                last = token;
            }
            return previous == KtTokens.COLONCOLON && last == KtTokens.CLASS_KEYWORD ? location : null;
        }

        private Site namedValueTemplateOperand(IrExpression argument, Site template, String declarationName) {
            var start = site(argument.getStartOffset());
            if (start == null) return null;
            var location = templateOperandLocation(start, template);
            if (location == null && argument instanceof IrGetEnumValue)
                location = templateOperandLocation(enumQualifierStart(start), template);
            if (location == null) return null;
            var span = sourceSpan(location, site(argument.getEndOffset()));
            if (span == null) return null;

            // A Unit or object read may have been inserted by the compiler. Require an
            // explicit identifier or qualified identifier ending in the resolved name.
            var lexer = new KotlinLexer();
            lexer.start(span);
            boolean needsIdentifier = true;
            String name = null;
            for (var token = lexer.getTokenType(); token != null; lexer.advance(), token = lexer.getTokenType()) {
                if (KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(token)) continue;
                if (needsIdentifier ? token != KtTokens.IDENTIFIER : token != KtTokens.DOT) return null;
                if (needsIdentifier) name = lexer.getTokenText();
                needsIdentifier = !needsIdentifier;
            }
            return !needsIdentifier && (declarationName.equals(name) ||
                ("`" + declarationName + "`").equals(name)) ? location : null;
        }

        private Site enumQualifierStart(Site member) {
            // FIR can give the enum value only the member token's span. Rewind
            // across a dotted identifier chain on its own line, then require
            // the long-template lexer to have indexed that exact first token.
            int column = entry.getColumnNumber(member.offset());
            var lexer = new KotlinLexer();
            lexer.start(lines.get(member.line()).substring(0, column));
            int first = -1;
            IElementType previous = null;
            for (var token = lexer.getTokenType(); token != null; lexer.advance(), token = lexer.getTokenType()) {
                if (KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(token)) continue;
                if (token == KtTokens.IDENTIFIER) {
                    if (previous != KtTokens.DOT) first = lexer.getTokenStart();
                } else if (token != KtTokens.DOT || previous != KtTokens.IDENTIFIER) {
                    first = -1;
                }
                previous = token;
            }
            return previous == KtTokens.DOT && first >= 0 ? site(member.offset() - column + first) : null;
        }

        private Site templateOperandLocation(Site start, Site template) {
            if (start == null || start.line() <= template.line()) return null;
            var position = new SourcePosition(start.line(), entry.getColumnNumber(start.offset()));
            var opening = splitOperators.templateOperands().get(position);
            if (opening == null || opening.line() < template.line() ||
                opening.line() == template.line() && opening.column() <= entry.getColumnNumber(template.offset()))
                return null;
            // Only the lexer's actual long-template entry can own this exact resolved argument.
            return splitOperandLocation(position);
        }

        private Site stringTemplateSite(IrStringConcatenation expression) {
            var site = site(expression.getStartOffset());
            return site != null && lines.get(site.line()).indexOf('"', entry.getColumnNumber(site.offset()))
                == entry.getColumnNumber(site.offset())
                ? site : null;
        }

        @Override public IrExpression visitSetValue(IrSetValue assignment) {
            super.visitSetValue(assignment);
            var owner = site(assignment.getStartOffset());
            if (scope != null && owner != null) {
                var original = assignment.getValue();
                var updated = continued(original, owner.line(), false);
                if (updated == original && assignment.getOrigin() == IrStatementOrigin.Companion.getEQ() &&
                    isAuthoredLocal(assignment.getSymbol())) {
                    updated = continuedStructuredAssignment(original, owner);
                    if (updated == original)
                        updated = instrumentSplitOperand(original, assignment.getOrigin(), owner.offset());
                }
                assignment.setValue(updated);
            }
            return assignment;
        }

        @Override public IrExpression visitSetField(IrSetField assignment) {
            super.visitSetField(assignment);
            var origin = assignment.getOrigin();
            if (origin == IrStatementOrigin.Companion.getEQ()) {
                var value = assignment.getValue();
                var location = backingFieldOperandLocation(assignment, origin, value);
                if (location != null) assignment.setValue(instrument(value, location));
            }
            return assignment;
        }

        private Site backingFieldOperandLocation(IrFieldAccessExpression field, IrStatementOrigin origin,
                                                 IrExpression value) {
            var owner = ownBackingFieldSite(field);
            if (owner == null) return null;
            int column = entry.getColumnNumber(owner.offset());
            String keyword = "field";

            var start = structuredValueStart(value);
            if (start == null) start = splitOperandStart(value);
            var proof = splitOperandToken(start);
            // Tie the typed field access in its own setter to the exact authored 'field' and operator.
            if (proof == null || proof.origin() != origin ||
                !new SourcePosition(owner.line(), column + keyword.length()).equals(proof.leftEnd()))
                return null;
            return splitOperandLocation(proof.operand());
        }

        private Site ownBackingFieldSite(IrFieldAccessExpression field) {
            if (accessorHookFrame == null || scope == null ||
                !(scope.getScopeOwnerSymbol().getOwner() instanceof IrSimpleFunction accessor) ||
                !(field.getReceiver() instanceof IrGetValue receiver) ||
                receiver.getSymbol() != accessorHookFrame.receiver().getSymbol()) return null;
            var property = field.getSymbol().getOwner().getCorrespondingPropertySymbol();
            if (property == null || property != accessor.getCorrespondingPropertySymbol() ||
                property.getOwner().getSetter() != accessor) return null;

            var owner = site(field.getStartOffset());
            if (owner == null) return null;
            int column = entry.getColumnNumber(owner.offset());
            String keyword = "field";
            return lines.get(owner.line()).startsWith(keyword, column) &&
                (!(field instanceof IrGetField) || field.getEndOffset() == owner.offset() + keyword.length())
                ? owner : null;
        }

        private Site structuredValueStart(IrExpression value) {
            if (value == null) return null;
            String keyword = conditionalKeyword(value);
            if (keyword != null) {
                var start = site(value.getStartOffset());
                return start != null && startsConditionalKeyword(start, keyword) ? start : null;
            }
            return nullChoiceValueStart(value);
        }

        private Site nullChoiceValueStart(IrExpression value) {
            var first = value;
            while (first instanceof IrBlock block && block.getOrigin() == IrStatementOrigin.Companion.getELVIS() &&
                   transparentNullChoice(block)) {
                first = ((IrVariable) block.getStatements().get(0)).getInitializer();
            }
            var receiver = safeCallReceiver(first);
            return receiver == value ? null : expressionSite(receiver);
        }

        private IrExpression continuedStructuredAssignment(IrExpression value, Site owner) {
            var start = structuredValueStart(value);
            if (start == null || start.line() <= owner.line()) return value;
            var proof = splitOperandToken(start);
            int column = entry.getColumnNumber(start.offset());
            if (proof == null || proof.origin() != IrStatementOrigin.Companion.getEQ() ||
                proof.operator().line() > start.line() ||
                proof.operator().line() == start.line() && proof.operator().column() >= column ||
                proof.operator().line() < owner.line() ||
                proof.operator().line() == owner.line() &&
                    proof.operator().column() <= entry.getColumnNumber(owner.offset())) return value;
            // The receiver or conditional keyword is the first executable token. Wrap the whole
            // authored value so the null choice or conditional still evaluates in place.
            var location = splitOperandLocation(new SourcePosition(start.line(), column));
            return location == null ? value : instrument(value, location);
        }

        private IrExpression continuedStructuredArgument(IrExpression value, int callLine, String parameterName) {
            var start = structuredValueStart(value);
            if (start == null || start.line() <= callLine || !conditionalArgumentPrefix(start.prefix(), parameterName))
                return value;
            var location = splitOperandLocation(new SourcePosition(start.line(), entry.getColumnNumber(start.offset())));
            return location == null ? value : instrument(value, location);
        }

        /** A regular IR argument can start after authored parentheses or an optional exact label on its line. */
        private static boolean conditionalArgumentPrefix(String prefix, String parameterName) {
            var lexer = new KotlinLexer();
            lexer.start(prefix);
            boolean label = false;
            boolean equals = false;
            boolean grouped = false;
            for (var token = lexer.getTokenType(); token != null; lexer.advance(), token = lexer.getTokenType()) {
                if (KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(token)) continue;
                if (!grouped && !label && token == KtTokens.IDENTIFIER) {
                    var spelling = prefix.substring(lexer.getTokenStart(), lexer.getTokenEnd());
                    if (!spelling.equals(parameterName) && !spelling.equals("`" + parameterName + "`")) return false;
                    label = true;
                } else if (label && !equals && token == KtTokens.EQ) {
                    equals = true;
                } else if (label == equals && token == KtTokens.LPAR) {
                    grouped = true;
                } else {
                    return false;
                }
            }
            return label == equals;
        }

        private boolean startsConditionalKeyword(Site start, String keyword) {
            var text = lines.get(start.line());
            int column = entry.getColumnNumber(start.offset());
            int after = column + keyword.length();
            return text.startsWith(keyword, column) &&
                (after >= text.length() || !Character.isJavaIdentifierPart(text.charAt(after)));
        }

        private static String conditionalKeyword(IrExpression value) {
            if (value instanceof IrTry) return "try";
            var origin = conditionalOrigin(value);
            if (origin == IrStatementOrigin.Companion.getIF()) return "if";
            if (origin == IrStatementOrigin.Companion.getWHEN()) return "when";
            return null;
        }

        private static IrStatementOrigin conditionalOrigin(IrExpression value) {
            return value instanceof IrWhen conditional ? conditional.getOrigin()
                : value instanceof IrBlock lowered ? lowered.getOrigin() : null;
        }

        @Override public IrExpression visitReturn(IrReturn expression) {
            super.visitReturn(expression);
            expression.setValue(explicitTransferOperand(expression, expression.getValue(), "return"));
            return expression;
        }

        @Override public IrExpression visitThrow(IrThrow expression) {
            super.visitThrow(expression);
            expression.setValue(explicitTransferOperand(expression, expression.getValue(), "throw"));
            return expression;
        }

        private IrExpression explicitTransferOperand(IrExpression transfer, IrExpression value, String keyword) {
            var owner = site(transfer.getStartOffset());
            if (scope == null || owner == null) return value;
            var text = lines.get(owner.line());
            int column = entry.getColumnNumber(owner.offset());
            int after = column + keyword.length();
            if (!text.startsWith(keyword, column) ||
                after < text.length() && Character.isJavaIdentifierPart(text.charAt(after))) return value;
            // The operand is evaluated while this callback is still in scope,
            // including a nonlocal return or an exception that exits it.
            var visibleComponents = collectionComponents;
            // A directly constructed value is still an explicit operand. FIR can start a qualified
            // constructor's source at its callee after the qualifier rather than at the whole call.
            boolean constructor = value instanceof IrConstructorCall call && call.getOrigin() == null;
            var operand = constructor ? site(value.getStartOffset()) : expressionSite(value);
            if (operand != null && operand.line() > owner.line() &&
                (operand.prefix().isEmpty() || constructor && CONSTRUCTOR_QUALIFIER.matcher(operand.prefix()).matches()) &&
                !splitOperators.statementHookLines().get(operand.line()))
                return instrument(value, operand, visibleComponents);
            var grouped = groupedTransferOperand(owner, value);
            return grouped == null ? value : instrument(value, grouped, visibleComponents);
        }

        /** Keep the whole conditional, null check or try/catch/finally inside the transfer operand.
         * The authored group and IR shape must identify the same source offset. */
        private Site groupedTransferOperand(Site owner, IrExpression value) {
            var proof = splitOperators.transferOperands().get(
                new SourcePosition(owner.line(), entry.getColumnNumber(owner.offset())));
            if (proof == null) return null;
            var origin = conditionalOrigin(value);
            boolean conditional = proof.keyword() == KtTokens.IF_KEYWORD && origin == IrStatementOrigin.Companion.getIF() ||
                proof.keyword() == KtTokens.WHEN_KEYWORD && origin == IrStatementOrigin.Companion.getWHEN() ||
                proof.keyword() == KtTokens.TRY_KEYWORD && value instanceof IrTry;
            boolean shortCircuit = value instanceof IrWhen when && shortCircuitOperand(when) != null;
            boolean nullChoice = value instanceof IrBlock block && transparentNullChoice(block);
            if (!conditional && !shortCircuit && !nullChoice) return null;
            var site = splitOperandLocation(proof.source());
            if (site == null) return null;
            if (site.offset() == value.getStartOffset()) return site;
            // FIR assigns the safe-call block the selector's start offset. Its
            // proven cached receiver, and the receiver of each nested safe call,
            // still retain the location where evaluation really begins.
            var receiver = safeCallReceiver(value);
            var receiverSite = receiver == value ? null : expressionSite(receiver);
            return receiverSite != null && receiverSite.offset() == site.offset() ? site : null;
        }

        private IrExpression safeCallReceiver(IrExpression value) {
            var receiver = value;
            while (receiver instanceof IrBlock block && block.getOrigin() == IrStatementOrigin.Companion.getSAFE_CALL() &&
                   transparentNullChoice(block)) {
                receiver = ((IrVariable) block.getStatements().get(0)).getInitializer();
            }
            return receiver;
        }

        @Override public IrExpression visitWhen(IrWhen expression) {
            super.visitWhen(expression);
            if (scope == null) return expression;
            var origin = expression.getOrigin();
            var branches = expression.getBranches();
            boolean and = origin == IrStatementOrigin.Companion.getANDAND();
            boolean or = origin == IrStatementOrigin.Companion.getOROR();
            if (and || or) {
                var owner = site(expression.getStartOffset());
                if (owner != null && branches.size() == 2 && branches.get(1) instanceof IrElseBranch) {
                    // The first condition evaluates the left operand. Only one result evaluates
                    // the right operand; the other is synthetic and can share the same source offset.
                    var lhs = branches.get(0);
                    var left = lhs.getCondition();
                    var rhs = branches.get(and ? 0 : 1);
                    var operand = rhs.getResult();
                    var value = operand;
                    boolean proven = shortCircuitOperand(expression) == operand;
                    if (proven && frameFunction != null && !frameFunction.isInline()) {
                        var location = splitOperandSite(structuredValueStart(operand), origin, left.getEndOffset());
                        if (location != null) value = instrument(operand, location);
                    }
                    if (value == operand) value = continued(operand, owner.line(), false, and ? "&&" : "||");
                    if (value == operand && proven)
                        value = instrumentSplitOperand(operand, origin, left.getEndOffset());
                    lhs.setCondition(continued(left, owner.line(), false));
                    rhs.setResult(value);
                }
                return expression;
            }
            boolean explicitBranch = origin == IrStatementOrigin.Companion.getIF() ||
                origin == IrStatementOrigin.Companion.getWHEN();
            var owner = explicitBranch ? site(expression.getStartOffset()) : null;
            boolean authoredCondition = owner != null && splitOperators.authoredConditionHeaders().contains(
                new SourcePosition(owner.line(), entry.getColumnNumber(owner.offset())));
            for (IrBranch branch : branches) {
                if (authoredCondition && !(branch instanceof IrElseBranch)) {
                    branch.setCondition(instrumentAuthoredCondition(branch.getCondition(), owner));
                }
                var value = branch.getResult();
                var nested = owner == null ? null : conditionalValueOnLaterLine(value, owner.line());
                if (nested != null) {
                    branch.setResult(instrument(value, nested));
                    continue;
                }
                var site = expressionSite(value);
                if (site == null) continue;
                if (site.prefix().equals("?:") ||
                    owner != null && site.line() > owner.line() && isUnbracedOperand(value, site))
                    branch.setResult(instrument(value, site));
            }
            return expression;
        }

        private IrExpression instrumentSplitOperand(IrExpression right, IrStatementOrigin origin, int leftEndOffset) {
            var location = splitOperandSite(right, origin, leftEndOffset);
            return location == null ? right : instrument(right, location);
        }

        private Site splitOperandSite(IrExpression right, IrStatementOrigin origin, int leftEndOffset) {
            return splitOperandSite(splitOperandStart(right), origin, leftEndOffset);
        }

        private Site splitOperandSite(Site right, IrStatementOrigin origin, int leftEndOffset) {
            var proof = splitOperandToken(right);
            var leftEnd = site(leftEndOffset);
            if (proof == null || proof.origin() != origin || leftEnd == null ||
                leftEnd.line() > proof.operator().line() || leftEnd.line() == proof.operator().line() &&
                entry.getColumnNumber(leftEnd.offset()) > proof.operator().column()) return null;
            return splitOperandLocation(proof.operand());
        }

        private SplitOperandToken splitOperandToken(IrExpression value) {
            return splitOperandToken(splitOperandStart(value));
        }

        private SplitOperandToken splitOperandToken(Site start) {
            return start == null ? null : splitOperators.operatorOperands().get(
                new SourcePosition(start.line(), entry.getColumnNumber(start.offset())));
        }

        private Site operatorOperandStart(IrExpression value) {
            var start = splitOperandStart(value);
            // Keep conditional IR inside inline helpers available for proving
            // the invocation of an authored callback.
            return start == null && frameFunction != null && !frameFunction.isInline()
                ? structuredValueStart(value) : start;
        }

        private Site splitOperandStart(IrExpression value) {
            // Grouped Boolean expressions lower to IrWhen, which may still start
            // at the first token of the authored operand.
            var start = value instanceof IrWhen when && shortCircuitOperand(when) != null
                ? site(value.getStartOffset()) : expressionSite(value);
            return start == null || splitOperators.statementHookLines().get(start.line()) ? null : start;
        }

        private Site splitOperandLocation(SourcePosition operand) {
            var lineOffsets = entry.getLineStartOffsets();
            if (operand.line() >= lineOffsets.length ||
                splitOperators.statementHookLines().get(operand.line())) return null;
            var location = site(lineOffsets[operand.line()] + operand.column());
            return location != null && location.line() == operand.line() ? location : null;
        }

        private IrExpression instrumentAuthoredCondition(IrExpression condition, Site owner) {
            var location = authoredConditionSite(condition);
            if (location == null || !startsSplitOperand(splitOperators.leadingTokens(), location))
                location = structuredBooleanConditionSite(condition);
            if (location == null || location.line() <= owner.line()) return condition;
            // Preserve the resolved whole condition. Its right operand remains
            // inside the branch that evaluates it.
            return instrument(condition, location);
        }

        private Site authoredConditionSite(IrExpression condition) {
            if (!condition.getType().equals(context.getIrBuiltIns().getBooleanType())) return null;
            if (condition instanceof IrCall call && call.getOrigin() == null) return expressionSite(call);
            if (!(condition instanceof IrWhen choice) || shortCircuitOperand(choice) == null ||
                !(choice.getBranches().get(0).getCondition() instanceof IrCall first) ||
                first.getOrigin() != null) return null;
            var functionFile = IrUtilsKt.getFileOrNull(first.getSymbol().getOwner());
            if (functionFile == null || !scriptFiles.contains(functionFile)) return null;
            // A resolved authored script call provides an exact source location.
            // Pure primitive guards still feed the inline exactly-once proof intact.
            var location = site(condition.getStartOffset());
            return location != null && location.offset() == first.getStartOffset() &&
                !splitOperators.statementHookLines().get(location.line()) ? location : null;
        }

        private Site structuredBooleanConditionSite(IrExpression condition) {
            if (!condition.getType().equals(context.getIrBuiltIns().getBooleanType())) return null;
            var keyword = conditionalKeyword(condition);
            Site start;
            if ("if".equals(keyword) || "when".equals(keyword)) {
                start = site(condition.getStartOffset());
                if (start == null || !startsConditionalKeyword(start, keyword)) return null;
            } else {
                start = nullChoiceValueStart(condition);
            }
            if (start == null || !conditionalArgumentPrefix(start.prefix(), "")) return null;
            return splitOperandLocation(new SourcePosition(start.line(), entry.getColumnNumber(start.offset())));
        }

        private IrExpression instrumentLoopCondition(IrLoop loop, Site owner, boolean provenTailScope) {
            var condition = loop.getCondition();
            var value = continued(condition, owner.line(), false);
            if (value != condition) return value;
            if (loop instanceof IrDoWhileLoop && !provenTailScope) return condition;
            var location = authoredConditionSite(condition);
            if (location == null) location = structuredBooleanConditionSite(condition);
            if (location == null || location.line() <= owner.line() ||
                !splitOperators.authoredLoopConditions().contains(
                    new SourcePosition(location.line(), entry.getColumnNumber(location.offset())))) return condition;
            return instrument(condition, location);
        }

        private Site conditionalValueOnLaterLine(IrExpression value, int ownerLine) {
            var keyword = conditionalKeyword(value);
            if (!"if".equals(keyword) && !"when".equals(keyword)) return null;
            var start = site(value.getStartOffset());
            if (start == null || start.line() <= ownerLine ||
                !startsConditionalKeyword(start, keyword) || !conditionalArgumentPrefix(start.prefix(), ""))
                return null;
            // Hook the whole resolved expression, retaining the associations of
            // its when labels or if/else branches inside the authored group.
            return splitOperandLocation(new SourcePosition(start.line(), entry.getColumnNumber(start.offset())));
        }

        @Override public IrExpression visitLoop(IrLoop loop) {
            var owner = site(loop.getStartOffset());
            if (scope != null && owner != null && loop instanceof IrDoWhileLoop tail && hasSafeTailScope(tail)) {
                var enclosingScalars = liveScalars;
                try {
                    var body = (IrComposite) tail.getBody();
                    transformScopedStatements(body.getStatements(), true);
                    // The condition shares the body declarations' scope. The
                    // surrounding statements keep the caller's original scope.
                    tail.setCondition(tail.getCondition().transform(this, null));
                    tail.setCondition(instrumentLoopCondition(tail, owner, true));
                    return tail;
                } finally {
                    liveScalars = enclosingScalars;
                }
            }
            var independentDoTail = scope != null && loop instanceof IrDoWhileLoop tail && hasUnbracedDoScope(tail, owner);
            super.visitLoop(loop);
            var body = loop.getBody();
            if (scope == null || owner == null) return loop;

            var origin = loop.getOrigin();
            if (origin == IrStatementOrigin.Companion.getWHILE_LOOP() ||
                origin == IrStatementOrigin.Companion.getDO_WHILE_LOOP()) {
                loop.setCondition(instrumentLoopCondition(loop, owner, independentDoTail));
                if (body != null) loop.setBody(instrumentUnbracedLoopBody(body, owner.line()));
            } else {
                int index = forBodyIndex(loop);
                if (index >= 0) {
                    // FIR places the source body after next() and any destructuring bindings.
                    // Preserve that order and do not hook the generated component calls here.
                    var statements = ((IrBlock) body).getStatements();
                    var enclosingScalars = liveScalars;
                    var visible = new LinkedHashMap<>(enclosingScalars);
                    var masked = new LinkedHashSet<Name>();
                    var bindings = new LinkedHashMap<Name, IrValueDeclaration>();
                    for (int local = 0; local < index; local++) {
                        var binding = (IrVariable) statements.get(local);
                        var name = binding.getName();
                        if (name.isSpecial()) continue;
                        masked.add(name);
                        visible.remove(name);
                        if (readableLoopBinding(binding)) bindings.put(name, binding);
                    }
                    liveScalars = visible;
                    try {
                        statements.set(index, instrumentUnbracedLoopBody((IrExpression) statements.get(index),
                            owner.line(), bindings, masked));
                    } finally {
                        liveScalars = enclosingScalars;
                    }
                }
            }
            return loop;
        }

        private static int forBodyIndex(IrLoop loop) {
            var origin = loop.getOrigin();
            if (origin != IrStatementOrigin.Companion.getFOR_LOOP_INNER_WHILE() ||
                !(loop.getBody() instanceof IrBlock lowered) || lowered.getOrigin() != origin) return -1;
            var statements = lowered.getStatements();
            int index = statements.size() - 1;
            return index >= 1 && statements.get(0) instanceof IrVariable variable && isForLoopVariable(variable) &&
                statements.get(index) instanceof IrExpression &&
                statements.subList(1, index).stream().allMatch(statement ->
                    statement instanceof IrVariable component && component.getInitializer() instanceof IrCall call &&
                    call.getOrigin() instanceof IrStatementOrigin.COMPONENT_N) ? index : -1;
        }

        private static boolean isForLoopVariable(IrVariable variable) {
            return variable.getOrigin() == IrDeclarationOrigin.Companion.getFOR_LOOP_VARIABLE() ||
                isArgumentTemporary(variable) && variable.getName().asString().equals("<destruct>");
        }

        private boolean readableLoopBinding(IrVariable variable) {
            if (variable.getInitializer() == null) return false;
            var types = context.getIrBuiltIns();
            var type = IrTypesKt.makeNotNull(variable.getType());
            return type.equals(types.getIntType()) || type.equals(types.getLongType()) ||
                type.equals(types.getDoubleType()) || type.equals(types.getBooleanType()) ||
                type.equals(types.getStringType());
        }

        private IrExpression instrumentUnbracedLoopBody(IrExpression body, int ownerLine) {
            return instrumentUnbracedLoopBody(body, ownerLine, Map.of(), Set.of());
        }

        private IrExpression instrumentUnbracedLoopBody(IrExpression body, int ownerLine,
                                                        Map<Name, IrValueDeclaration> bindings, Set<Name> maskedBindings) {
            var value = loopBodyValue(body);
            var location = expressionSite(value);
            if (location == null || location.line() <= ownerLine || !isUnbracedOperand(value, location))
                location = unbracedConditionalLoopSite(body, ownerLine);
            if (location == null) return body;
            // Reads occur after next() and every resolved component initializer.
            // The loop's own scalar bindings take priority over masked caller names.
            var instrumented = BuildersKt.IrBlockImpl(location.offset(), value.getEndOffset(), value.getType(), null,
                List.of(continuationCall(location, bindings, maskedBindings), value));
            if (body == value) return instrumented;
            ((IrTypeOperatorCall) body).setArgument(instrumented);
            return body;
        }

        private static IrExpression loopBodyValue(IrExpression body) {
            return body instanceof IrTypeOperatorCall conversion &&
                conversion.getOperator() == IrTypeOperator.IMPLICIT_COERCION_TO_UNIT
                ? conversion.getArgument() : body;
        }

        private Site unbracedConditionalLoopSite(IrExpression body, int ownerLine) {
            var value = loopBodyValue(body);
            if (value == null) return null;
            // Match the IR's whole conditional before any arm executes.
            var start = site(value.getStartOffset());
            var keyword = conditionalKeyword(value);
            if (keyword == null || start == null || start.line() <= ownerLine ||
                !startsConditionalKeyword(start, keyword) || !conditionalArgumentPrefix(start.prefix(), ""))
                return null;
            return splitOperandLocation(new SourcePosition(start.line(), entry.getColumnNumber(start.offset())));
        }

        private boolean isUnbracedOperand(IrExpression value, Site site) {
            if (!site.prefix().isEmpty()) return false;
            // The source wrapper avoids unary operators and parenthesized bodies whose syntax can
            // continue the preceding expression. The resolved IR supplies the actual body value.
            if (value instanceof IrCall call) {
                String name = call.getSymbol().getOwner().getName().asString();
                char sign = switch (name) {
                    case "unaryPlus" -> '+';
                    case "unaryMinus" -> '-';
                    default -> 0;
                };
                if (sign != 0 && lines.get(site.line()).stripLeading().startsWith(String.valueOf(sign))) return true;
            }
            return GROUPED_BODY.matcher(lines.get(site.line() - 1)).find();
        }

        private static boolean isArgumentTemporary(IrVariable variable) {
            return variable.getOrigin() == IrDeclarationOrigin.Companion.getIR_TEMPORARY_VARIABLE();
        }

        private Site site(int offset) {
            if (offset < 0 || offset > entry.getMaxOffset()) return null;
            int line = entry.getLineNumber(offset);
            if (line < 0 || line >= lines.size()) return null;
            var text = lines.get(line);
            int column = entry.getColumnNumber(offset);
            if (column < 0 || column > text.length()) return null;
            return new Site(offset, line, text.substring(0, column).strip());
        }

        private Site expressionSite(IrExpression value) {
            if (value instanceof IrStringConcatenation template) return stringTemplateSite(template);
            boolean reference = value instanceof IrFunctionReference || value instanceof IrPropertyReference ||
                                value instanceof IrRichCallableReference;
            boolean sourceTypeOperator = value instanceof IrTypeOperatorCall conversion &&
                                         isSourceTypeOperator(conversion);
            // A source try is an expression too. Keep the complete catch/finally region inside its
            // original branch, and add the continuation stop before evaluating that intact region.
            if (!(value instanceof IrCall || value instanceof IrConst || value instanceof IrGetValue ||
                  value instanceof IrGetField || value instanceof IrTry || reference || sourceTypeOperator)) return null;
            if (value instanceof IrGetValue get && get.getSymbol().getOwner() instanceof IrVariable variable &&
                isArgumentTemporary(variable)) return null;
            var location = site(value.getStartOffset());
            if (location == null || splitOperators.statementHookLines().get(location.line()))
                return null;
            if (value instanceof IrTry) {
                var text = lines.get(location.line());
                int column = entry.getColumnNumber(location.offset());
                int after = column + 3;
                if (!text.startsWith("try", column) ||
                    after < text.length() && Character.isJavaIdentifierPart(text.charAt(after))) return null;
            }
            if (reference && !hasReferenceOperator(location, value.getEndOffset())) return null;
            if (value instanceof IrCall call && !location.prefix().equals(".") && !location.prefix().equals("?.")) {
                if (splitSelector(location) && isSelectorCall(call) &&
                    call.getSymbol().getOwner().getParameters().stream().anyMatch(p -> isReceiver(p.getKind())))
                    return null; // The selector already stops after its receiver evaluates.
                var receiver = expressionSite(call.getDispatchReceiver());
                if (receiver != null && receiver.line() == location.line() && receiver.offset() < location.offset())
                    return receiver;
            }
            return location;
        }

        @Override public IrExpression visitCallableReference(IrCallableReference<?> reference) {
            super.visitCallableReference(reference);
            if (reference instanceof IrFunctionReference || reference instanceof IrPropertyReference)
                return instrumentCallableReference(reference, reference.getArguments());
            return reference;
        }

        @Override public IrExpression visitRichCallableReference(IrRichCallableReference<?> reference) {
            super.visitRichCallableReference(reference);
            return instrumentCallableReference(reference, reference.getBoundValues());
        }

        @Override public IrExpression visitClassReference(IrClassReference reference) {
            super.visitClassReference(reference);
            return instrumentUnboundReference(reference, KtTokens.CLASS_KEYWORD);
        }

        @Override public IrExpression visitGetClass(IrGetClass reference) {
            super.visitGetClass(reference);
            reference.setArgument(splitReferenceReceiver(reference, reference.getArgument(), KtTokens.CLASS_KEYWORD));
            return reference;
        }

        private IrExpression instrumentCallableReference(IrExpression reference, List<IrExpression> arguments) {
            if (scope == null || frameFunction == null || frameFunction.isInline()) return reference;
            int receiverIndex = -1;
            for (int i = 0; i < arguments.size(); i++) {
                if (arguments.get(i) == null) continue;
                if (receiverIndex >= 0) return reference;
                receiverIndex = i;
            }
            if (receiverIndex < 0) return instrumentUnboundReference(reference, KtTokens.IDENTIFIER);
            arguments.set(receiverIndex, splitReferenceReceiver(reference, arguments.get(receiverIndex), KtTokens.IDENTIFIER));
            return reference;
        }

        private IrExpression instrumentUnboundReference(IrExpression reference, IElementType expected) {
            if (scope == null || frameFunction == null || frameFunction.isInline()) return reference;
            var start = site(reference.getStartOffset());
            var span = sourceSpan(start, site(reference.getEndOffset()));
            if (span == null) return reference;

            // No receiver value exists. Accept only an authored ::name or a
            // possibly parameterized classifier followed by ::name in this IR span.
            var lexer = new KotlinLexer();
            lexer.start(span);
            boolean hasOperator = false;
            SourcePosition name = null;
            boolean qualifier = false;
            boolean needsIdentifier = true;
            boolean canStartTypeArguments = false;
            int typeArgumentDepth = 0;
            for (var token = lexer.getTokenType(); token != null; lexer.advance(), token = lexer.getTokenType()) {
                if (KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(token)) continue;
                if (name != null) return reference;
                if (typeArgumentDepth > 0) {
                    // FIR already resolved the type arguments. Skip nested types,
                    // projections and function types without mistaking any inner
                    // tokens for the reference operator.
                    if (token == KtTokens.LT) typeArgumentDepth++;
                    if (token == KtTokens.GT) typeArgumentDepth--;
                    if (token == KtTokens.COLONCOLON) return reference;
                } else if (hasOperator) {
                    if (token != expected) return reference;
                    name = sourcePosition(start, lexer.getTokenStart());
                } else if (token == KtTokens.COLONCOLON && (!qualifier || !needsIdentifier)) {
                    if (!qualifier && expected == KtTokens.CLASS_KEYWORD) return reference;
                    hasOperator = true;
                } else if (token == KtTokens.IDENTIFIER && needsIdentifier) {
                    qualifier = true;
                    needsIdentifier = false;
                    canStartTypeArguments = true;
                } else if (token == KtTokens.LT && canStartTypeArguments) {
                    typeArgumentDepth = 1;
                    canStartTypeArguments = false;
                } else if (token == KtTokens.DOT && !needsIdentifier) {
                    needsIdentifier = true;
                    canStartTypeArguments = false;
                } else {
                    return reference;
                }
            }
            // Parentheses permit the operator to begin the continuation line.
            if (name == null || name.line() <= start.line()) return reference;
            var location = splitOperandLocation(name);
            if (location == null || location.offset() >= reference.getEndOffset()) return reference;

            // Keep the original typed reference as the result for Native lowering.
            // Preserve its source span for the enclosing expression.
            return BuildersKt.IrBlockImpl(reference.getStartOffset(), reference.getEndOffset(),
                reference.getType(), null, List.of(continuationCall(location), reference));
        }

        private IrExpression splitReferenceReceiver(IrExpression reference, IrExpression receiver, IElementType expected) {
            if (scope == null || frameFunction == null || frameFunction.isInline()) return receiver;
            var receiverStart = site(receiver.getStartOffset());
            if (receiverStart == null) return receiver;
            var receiverEnd = site(receiver.getEndOffset());
            var span = sourceSpan(receiverEnd, site(reference.getEndOffset()));
            if (span == null) return receiver;
            var lexer = new KotlinLexer();
            lexer.start(span);
            boolean hasOperator = false;
            for (var token = lexer.getTokenType(); token != null; lexer.advance(), token = lexer.getTokenType()) {
                if (KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(token)) continue;
                if (!hasOperator) {
                    if (token == KtTokens.RPAR) continue;
                    if (token != KtTokens.COLONCOLON) return receiver;
                    hasOperator = true;
                    continue;
                }
                if (token != expected) return receiver;
                var name = sourcePosition(receiverEnd, lexer.getTokenStart());
                // The reference can share the receiver's closing line.
                if (name.line() <= receiverStart.line()) return receiver;
                var location = splitOperandLocation(name);
                if (location == null || location.offset() >= reference.getEndOffset()) return receiver;

                // Keep the original reference node for Native lowering.
                // Evaluate the receiver once, then stop before the reference operation.
                var bound = scope.createTemporaryVariable(receiver, "debugBoundReceiver", false,
                    IrDeclarationOrigin.Companion.getIR_TEMPORARY_VARIABLE(), receiver.getType(),
                    receiver.getStartOffset(), receiver.getEndOffset(), false);
                var read = BuildersKt.IrGetValueImpl(location.offset(), location.offset(), bound.getSymbol(), null);
                return BuildersKt.IrBlockImpl(receiver.getStartOffset(), receiver.getEndOffset(),
                    receiver.getType(), null, List.of(bound, continuationCall(location), read));
            }
            return receiver;
        }

        @Override public IrExpression visitTypeOperator(IrTypeOperatorCall conversion) {
            super.visitTypeOperator(conversion);
            if (scope == null || frameFunction == null || frameFunction.isInline()) return conversion;
            var argument = conversion.getArgument();
            var operator = explicitTypeOperator(conversion);
            if (operator == null) return conversion;
            var proof = splitOperators.typeOperands().get(operator);
            if (proof == null || proof.operation() != conversion.getOperator()) return conversion;
            if (proof.type().line() == operator.line()) {
                var argumentStart = site(argument.getStartOffset());
                if (argumentStart == null || proof.type().line() <= argumentStart.line()) return conversion;
                if (argument instanceof IrTypeOperatorCall previous && explicitTypeOperator(previous) != null)
                    return conversion;
            }
            var location = splitOperandLocation(proof.type());
            if (location == null || location.offset() >= conversion.getEndOffset()) return conversion;

            // Read the exact source value once, then stop before the resolved
            // cast or check. Preserve the argument span for enclosing hooks.
            var evaluated = scope.createTemporaryVariable(argument, "debugTypeOperand", false,
                IrDeclarationOrigin.Companion.getIR_TEMPORARY_VARIABLE(), argument.getType(),
                argument.getStartOffset(), argument.getEndOffset(), false);
            var read = BuildersKt.IrGetValueImpl(location.offset(), location.offset(), evaluated.getSymbol(), null);
            conversion.setArgument(BuildersKt.IrBlockImpl(argument.getStartOffset(), argument.getEndOffset(),
                argument.getType(), null, List.of(evaluated, continuationCall(location), read)));
            return conversion;
        }

        private boolean isSourceTypeOperator(IrTypeOperatorCall expression) {
            return expression.getOperator() == IrTypeOperator.SAM_CONVERSION || explicitTypeOperator(expression) != null;
        }

        private SourcePosition explicitTypeOperator(IrTypeOperatorCall expression) {
            if (!SplitOperators.TYPE_OPERATORS.containsValue(expression.getOperator())) return null;
            var start = site(expression.getArgument().getEndOffset());
            var end = site(expression.getEndOffset());
            var tail = sourceSpan(start, end);
            if (tail == null) return null;
            var lexer = new KotlinLexer();
            lexer.start(tail);
            for (var token = lexer.getTokenType(); token != null; lexer.advance(), token = lexer.getTokenType()) {
                // The compiler omits parentheses around the operand. Only
                // closing groups and trivia can separate its end from an
                // authored operator. No other expression token may be skipped.
                if (token == KtTokens.RPAR || KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(token)) continue;
                if (SplitOperators.TYPE_OPERATORS.get(token) != expression.getOperator()) return null;
                return sourcePosition(start, lexer.getTokenStart());
            }
            return null;
        }

        private SourcePosition sourcePosition(Site start, int relativeOffset) {
            int line = start.line();
            int column = entry.getColumnNumber(start.offset()) + relativeOffset;
            while (column > lines.get(line).length()) {
                column -= lines.get(line).length() + 1;
                line++;
            }
            return new SourcePosition(line, column);
        }

        private boolean matchesGroupedReceiverEnd(Site resolved, SourcePosition lexical) {
            if (new SourcePosition(resolved.line(), entry.getColumnNumber(resolved.offset())).equals(lexical))
                return true;
            var lineStarts = entry.getLineStartOffsets();
            if (lexical.line() >= lineStarts.length) return false;
            var end = site(lineStarts[lexical.line()] + lexical.column());
            if (end == null || end.line() != lexical.line()) return false;
            var tail = sourceSpan(resolved, end);
            if (tail == null) return false;
            var lexer = new KotlinLexer();
            lexer.start(tail);
            boolean closesGroup = false;
            for (var token = lexer.getTokenType(); token != null; lexer.advance(), token = lexer.getTokenType()) {
                if (token == KtTokens.RPAR) closesGroup = true;
                else if (!KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(token)) return false;
            }
            return closesGroup;
        }

        private CharSequence sourceSpan(Site start, Site end) {
            if (start == null || end == null || start.offset() >= end.offset()) return null;
            int startColumn = entry.getColumnNumber(start.offset());
            int endColumn = entry.getColumnNumber(end.offset());
            var tail = new StringBuilder();
            for (int line = start.line(); line <= end.line(); line++) {
                if (line > start.line()) tail.append('\n');
                var text = lines.get(line);
                int from = line == start.line() ? startColumn : 0;
                int to = line == end.line() ? endColumn : text.length();
                if (from < 0 || from > to || to > text.length()) return null;
                tail.append(text, from, to);
            }
            return tail;
        }

        private boolean hasReferenceOperator(Site start, int endOffset) {
            var end = site(endOffset);
            if (end == null || endOffset <= start.offset() || end.line() < start.line()) return false;
            // Use compiler line/column mapping to tolerate CRLF normalization. The bound receiver can span lines.
            for (int line = start.line(); line <= end.line(); line++) {
                var text = lines.get(line);
                int first = line == start.line() ? entry.getColumnNumber(start.offset()) : 0;
                int limit = line == end.line() ? entry.getColumnNumber(endOffset) : text.length();
                int operator = text.indexOf("::", first);
                if (operator >= 0 && operator + 2 <= limit) return true;
            }
            return false;
        }

        private IrExpression continued(IrExpression value, int previousLine, boolean named) {
            return continued(value, previousLine, named, null);
        }

        private IrExpression continued(IrExpression value, int previousLine, boolean named, String operator) {
            var site = expressionSite(value);
            if (site == null || site.line() <= previousLine) return value;
            if (!site.prefix().isEmpty() && !site.prefix().equals(operator) &&
                !(named && NAMED.matcher(site.prefix()).matches())) return value;
            return instrument(value, site);
        }

        private IrExpression instrument(IrExpression value, Site site) {
            return instrument(value, site, collectionComponents);
        }

        private IrExpression instrument(IrExpression value, Site site, Map<Name, IrValueDeclaration> components) {
            return BuildersKt.IrBlockImpl(site.offset(), value.getEndOffset(), value.getType(), null,
                List.of(continuationCall(site, components), value));
        }

        private IrExpression continuationCall(Site site) {
            return continuationCall(site, collectionComponents);
        }

        private IrExpression continuationCall(Site site, Map<Name, IrValueDeclaration> components) {
            return continuationCall(site, components, Set.of());
        }

        private IrExpression refreshLocalStatement(IrCall original) {
            if (!isNamedCall(original, "godot.binding.ScriptBreaks.line", 3) &&
                !isNamedCall(original, "godot.binding.ScriptBreaks.line", 4)) return original;
            var location = site(original.getStartOffset());
            var args = original.getArguments();
            if (location == null || !splitOperators.statementHookLines().get(location.line()) ||
                !(original.getDispatchReceiver() instanceof IrGetObjectValue) ||
                !(args.get(1) instanceof IrConst line) || !Integer.valueOf(location.line() + 1).equals(line.getValue()) ||
                !(args.get(2) instanceof IrConst path) || !source.equals(path.getValue())) return original;
            var statementLocals = new LinkedHashMap<Name, IrExpression>();
            if (args.size() == 4) {
                if (!(args.get(3) instanceof IrCall array) || !isNamedCall(array, "kotlin.arrayOf", 1) ||
                    !(array.getArguments().get(0) instanceof IrVararg entries)) return original;
                var elements = entries.getElements();
                if (elements.size() % 2 != 0) return original;
                for (int index = 0; index < elements.size(); index += 2) {
                    if (!(elements.get(index) instanceof IrConst key) || !(key.getValue() instanceof String name) ||
                        !(elements.get(index + 1) instanceof IrExpression value) ||
                        !(primitiveEqualityOperand(value) instanceof IrGetValue)) return original;
                    statementLocals.put(Name.identifier(name), value);
                }
            }
            if (liveScalars.isEmpty() && collectionComponents.isEmpty() && hiddenInlineBindings.isEmpty()) return original;
            return continuationCall(location, collectionComponents, Set.of(), statementLocals);
        }

        private IrExpression continuationCall(Site site, Map<Name, IrValueDeclaration> components, Set<Name> maskedBindings) {
            return continuationCall(site, components, maskedBindings, Map.of());
        }

        private IrExpression continuationCall(Site site, Map<Name, IrValueDeclaration> components, Set<Name> maskedBindings,
                                              Map<Name, IrExpression> statementLocals) {
            if (!hiddenInlineBindings.isEmpty()) {
                var scoped = new LinkedHashSet<>(maskedBindings);
                scoped.addAll(hiddenInlineBindings);
                maskedBindings = scoped;
            }
            var innerBindings = maskedBindings;
            if (!catchBindings.isEmpty()) {
                var scoped = new LinkedHashSet<>(maskedBindings);
                scoped.addAll(catchBindings.keySet());
                maskedBindings = scoped;
            }
            if ((liveScalars.isEmpty() && components.isEmpty() && maskedBindings.isEmpty()) || frameFunction == null)
                return lineCall(site);
            var declaration = site(frameFunction.getStartOffset());
            if (declaration == null) return lineCall(site);

            int offset = site.offset();
            var types = context.getIrBuiltIns();
            var call = BuildersKt.IrCallImpl(offset, offset, types.getUnitType(), localsHook, 0, null, null);
            setLineArguments(call, site);
            if (accessorHookFrame != null) {
                setAccessorIdentity(call, accessorHookFrame, 1);
            } else {
                call.getArguments().set(2, IrConstImpl.Companion.string(offset, offset, types.getStringType(),
                    frameFunction.getName().asString()));
                call.getArguments().set(3, BuildersKt.IrConstImpl(offset, offset, types.getIntType(), IrConstKind.Int.INSTANCE,
                    declaration.line() + 1));
            }
            var fields = new ArrayList<IrVarargElement>();
            Map<Name, ? extends IrValueDeclaration> reads = liveScalars;
            if (!components.isEmpty() || !catchBindings.isEmpty()) {
                var combined = new LinkedHashMap<Name, IrValueDeclaration>(liveScalars);
                combined.putAll(components);
                for (var binding : catchBindings.entrySet()) {
                    if (binding.getValue() != null && !innerBindings.contains(binding.getKey()))
                        combined.putIfAbsent(binding.getKey(), binding.getValue());
                }
                reads = combined;
            }
            var owner = scope.getScopeOwnerSymbol().getOwner();
            boolean namedLocal = owner == namedLocalBody;
            boolean scopedCallback = namedLocal || inlineFrameBodies.contains(owner) || scopedResultBodies.contains(owner);
            for (var variable : reads.values()) {
                if (statementLocals.containsKey(variable.getName())) continue;
                fields.add(IrConstImpl.Companion.string(offset, offset, types.getStringType(),
                    variable.getName().asString()));
                var read = BuildersKt.IrGetValueImpl(offset, offset, variable.getType(), variable.getSymbol(), null);
                fields.add(BuildersKt.IrTypeOperatorCallImpl(offset, offset, types.getAnyNType(),
                    IrTypeOperator.IMPLICIT_CAST, types.getAnyNType(), read));
                // Proven late-assigned scalars and direct callback components can add a
                // name that the token-based statement snapshot did not recognize.
                IrExpression introduced;
                // A group or selector can follow an initialized callback local
                // without a lexical statement snapshot at that boundary.
                boolean authoredCallbackLocal = scopedCallback && variable instanceof IrVariable local &&
                    local.getParent() == owner;
                if (namedLocal || maskedBindings.contains(variable.getName()) || authoredCallbackLocal ||
                    authoredWhenSubjects.contains(variable.getSymbol())) {
                    introduced = IrConstImpl.Companion.string(offset, offset, types.getStringType(), "lexical-binding");
                } else if (components.containsKey(variable.getName())) {
                    introduced = IrConstImpl.Companion.string(offset, offset, types.getStringType(), "map-component");
                } else if (!variable.getType().equals(IrTypesKt.makeNotNull(variable.getType()))) {
                    introduced = IrConstImpl.Companion.string(offset, offset, types.getStringType(), "nullable-scalar");
                } else {
                    introduced = BuildersKt.IrConstImpl(offset, offset, types.getBooleanType(), IrConstKind.Boolean.INSTANCE,
                        variable instanceof IrVariable local && local.getInitializer() == null);
                }
                fields.add(BuildersKt.IrTypeOperatorCallImpl(offset, offset, types.getAnyNType(),
                    IrTypeOperator.IMPLICIT_CAST, types.getAnyNType(), introduced));
            }
            for (var local : statementLocals.entrySet()) {
                fields.add(IrConstImpl.Companion.string(offset, offset, types.getStringType(), local.getKey().asString()));
                fields.add(local.getValue());
                fields.add(IrConstImpl.Companion.string(offset, offset, types.getStringType(), "statement-local"));
            }
            for (var name : maskedBindings) {
                if (reads.containsKey(name) || statementLocals.containsKey(name)) continue;
                fields.add(IrConstImpl.Companion.string(offset, offset, types.getStringType(), name.asString()));
                fields.add(IrConstImpl.Companion.string(offset, offset, types.getStringType(), ""));
                fields.add(IrConstImpl.Companion.string(offset, offset, types.getStringType(), "masked-local"));
            }
            var arrayType = localsHook.getOwner().getParameters().get(4).getType();
            call.getArguments().set(4, BuildersKt.IrVarargImpl(offset, offset, arrayType, types.getAnyNType(), fields));
            var active = BuildersKt.IrCallImpl(offset, offset, types.getBooleanType(), activeHook, 0, null, null);
            return BuildersKt.IrWhenImpl(offset, offset, types.getUnitType(), IrStatementOrigin.Companion.getIF(),
                List.of(BuildersKt.IrBranchImpl(offset, offset, active, onlyInOwnedFrame(call))));
        }

        // Accessor stops, including computed continuation operands, belong to the
        // active receiver's accessor frame. A foreign or debugger-driven read must
        // leave the caller snapshot alone even on the same source line.
        private IrExpression onlyInOwnedFrame(IrCall call) {
            if (!insidePropertyAccessor && !insideMemberOperator) return call;
            var types = context.getIrBuiltIns();
            int o = call.getStartOffset();
            if (insideMemberOperator) {
                if (memberOperatorFrameToken == null)
                    return BuildersKt.IrBlockImpl(o, call.getEndOffset(), types.getUnitType(), null, List.of());
                var active = BuildersKt.IrCallImpl(o, o, types.getBooleanType(), inMemberOperator, 0, null, null);
                active.getArguments().set(0,
                    BuildersKt.IrGetValueImpl(o, o, memberOperatorFrameToken.getSymbol(), null));
                return BuildersKt.IrWhenImpl(o, call.getEndOffset(), types.getUnitType(),
                    IrStatementOrigin.Companion.getIF(), List.of(BuildersKt.IrBranchImpl(o, o, active, call)));
            }
            if (accessorHookFrame == null)
                return BuildersKt.IrBlockImpl(o, call.getEndOffset(), types.getUnitType(), null, List.of());
            var active = BuildersKt.IrCallImpl(o, o, types.getBooleanType(), inAccessor, 0, null, null);
            var receiver = BuildersKt.IrGetValueImpl(o, o, accessorHookFrame.receiver().getSymbol(), null);
            active.getArguments().set(0, BuildersKt.IrTypeOperatorCallImpl(o, o, types.getAnyNType(),
                IrTypeOperator.IMPLICIT_CAST, types.getAnyNType(), receiver));
            setAccessorIdentity(active, accessorHookFrame, 1);
            return BuildersKt.IrWhenImpl(o, call.getEndOffset(), types.getUnitType(),
                IrStatementOrigin.Companion.getIF(), List.of(BuildersKt.IrBranchImpl(o, o, active, call)));
        }

        private IrExpression lineCall(Site site) {
            int offset = site.offset();
            var types = context.getIrBuiltIns();
            var call = BuildersKt.IrCallImpl(offset, offset, types.getUnitType(), hook, 0, null, null);
            setLineArguments(call, site);
            return onlyInOwnedFrame(call);
        }

        private void setLineArguments(IrCall call, Site site) {
            int offset = site.offset();
            var types = context.getIrBuiltIns();
            call.getArguments().set(0, BuildersKt.IrConstImpl(offset, offset, types.getIntType(), IrConstKind.Int.INSTANCE,
                site.line() + 1));
            call.getArguments().set(1, IrConstImpl.Companion.string(offset, offset, types.getStringType(), source));
        }
    }
}
