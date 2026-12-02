import java.nio.file.Files;
import java.nio.file.Path;
import org.jetbrains.kotlin.backend.common.extensions.IrGenerationExtension;
import org.jetbrains.kotlin.backend.common.extensions.IrPluginContext;
import org.jetbrains.kotlin.compiler.plugin.CompilerPluginRegistrar;
import org.jetbrains.kotlin.config.CompilerConfiguration;
import org.jetbrains.kotlin.ir.declarations.IrModuleFragment;
import org.jetbrains.kotlin.ir.expressions.IrCallableReference;
import org.jetbrains.kotlin.ir.expressions.IrClassReference;
import org.jetbrains.kotlin.ir.expressions.IrGetClass;
import org.jetbrains.kotlin.ir.expressions.IrExpression;
import org.jetbrains.kotlin.ir.expressions.IrRichCallableReference;
import org.jetbrains.kotlin.ir.visitors.IrElementTransformerVoid;

public final class ReferenceIr extends CompilerPluginRegistrar {
    public boolean getSupportsK2() { return true; }
    public String getPluginId() { return "fixture.referenceir"; }
    public void registerExtensions(ExtensionStorage storage, CompilerConfiguration conf) {
        storage.registerExtension(IrGenerationExtension.Companion, new IrGenerationExtension() {
            public void generate(IrModuleFragment module, IrPluginContext context) {
                for (var file : module.getFiles()) {
                    String src;
                    try { src = Files.readString(Path.of(file.getFileEntry().getName())); }
                    catch (Exception e) { throw new RuntimeException(e); }
                    file.transform(new IrElementTransformerVoid() {
                        private void record(IrExpression expression, String detail) {
                            int a = expression.getStartOffset();
                            int b = expression.getEndOffset();
                            var excerpt = 0 <= a && a <= b && b <= src.length()
                                ? src.substring(a, b).replace("\n", "\\n") : "-";
                            System.err.println(expression.getClass().getSimpleName() + " " + a + "-" + b +
                                " " + detail + " " + excerpt);
                        }
                        @Override public IrExpression visitCallableReference(IrCallableReference<?> expression) {
                            record(expression, "args=" + expression.getArguments().stream().filter(arg -> arg != null).count());
                            expression.getArguments().stream().filter(arg -> arg != null).forEach(value -> record(value, "receiver"));
                            return super.visitCallableReference(expression);
                        }
                        @Override public IrExpression visitRichCallableReference(IrRichCallableReference<?> expression) {
                            record(expression, "values=" + expression.getBoundValues().size());
                            expression.getBoundValues().forEach(value -> record(value, "receiver"));
                            return super.visitRichCallableReference(expression);
                        }
                        @Override public IrExpression visitGetClass(IrGetClass expression) {
                            record(expression, "dynamic");
                            record(expression.getArgument(), "receiver");
                            return super.visitGetClass(expression);
                        }
                        @Override public IrExpression visitClassReference(IrClassReference expression) {
                            record(expression, "static");
                            return super.visitClassReference(expression);
                        }
                    }, null);
                }
            }
        });
    }
}
