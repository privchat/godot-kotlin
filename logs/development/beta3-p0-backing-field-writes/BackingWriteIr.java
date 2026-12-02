import java.nio.file.Files;
import java.nio.file.Path;
import org.jetbrains.kotlin.backend.common.extensions.IrGenerationExtension;
import org.jetbrains.kotlin.backend.common.extensions.IrPluginContext;
import org.jetbrains.kotlin.compiler.plugin.CompilerPluginRegistrar;
import org.jetbrains.kotlin.config.CompilerConfiguration;
import org.jetbrains.kotlin.ir.declarations.IrModuleFragment;
import org.jetbrains.kotlin.ir.expressions.IrExpression;
import org.jetbrains.kotlin.ir.expressions.IrSetField;
import org.jetbrains.kotlin.ir.visitors.IrElementTransformerVoid;

public final class BackingWriteIr extends CompilerPluginRegistrar {
    public boolean getSupportsK2() { return true; }
    public String getPluginId() { return "fixture.backingwriteir"; }
    public void registerExtensions(ExtensionStorage storage, CompilerConfiguration conf) {
        storage.registerExtension(IrGenerationExtension.Companion, new IrGenerationExtension() {
            public void generate(IrModuleFragment module, IrPluginContext context) {
                for (var file : module.getFiles()) {
                    var entry = file.getFileEntry();
                    String src;
                    try { src = Files.readString(Path.of(entry.getName())); }
                    catch (Exception e) { throw new RuntimeException(e); }
                    file.transform(new IrElementTransformerVoid() {
                        private void record(IrExpression expression, String detail) {
                            int start = expression.getStartOffset();
                            int end = expression.getEndOffset();
                            if (start < 0 || start > end || end > src.length()) return;
                            var excerpt = src.substring(start, end).replace("\n", "\\n").stripTrailing();
                            System.err.println(detail + " " + expression.getClass().getSimpleName() + " line=" +
                                (entry.getLineNumber(start) + 1) + " " + start + "-" + end + " " + excerpt);
                        }
                        @Override public IrExpression visitSetField(IrSetField expression) {
                            var property = expression.getSymbol().getOwner().getCorrespondingPropertySymbol();
                            record(expression, "assignment origin=" + expression.getOrigin() +
                                " property=" + (property == null ? null : property.getOwner().getName()));
                            if (expression.getReceiver() != null) record(expression.getReceiver(), "receiver");
                            record(expression.getValue(), "value");
                            return super.visitSetField(expression);
                        }
                    }, null);
                }
            }
        });
    }
}
