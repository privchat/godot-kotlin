# 触控映射的窗口与应用验收入口

基线 d6c42e13c。此前 --mapped 仅可无头运行。现在两个双语窗口驱动支持按相同开关生成映射组，自动归档双语截图和日志。应用验收核对脚本摘要、两端调用参数与逐帧摘要，临时工程附带脚本，并向对应场景传递 --mapped。保留普通触控缩放流程。

本轮只有共享桌面。python3 -B parity/test_window_mips.py -v 通过 15 项，包括共享桌面拒绝启动和模拟启动参数检查。按[官方无头对照](../stable-4.8-touch-mapped/README.md)复跑两语言、两场景和两种模式，再用 python3 -B parity/check_touch_exports.py --logs binding/build/new-touch-exports 运行双档包。16 次均退出 0，默认仍复现三处漏接，映射后两档均命中五处。执行 python3 -B logs/development/stable-4.8-touch-window-route/verify.py 可复核。

下列命令仅供已配备独立桌面和非激活构建的环境使用。本轮未启动窗口，未验证原生截图与实际 GPU 输出。ENGINE 和 MONO 指向匹配 4.8-stable 的非激活二进制，MONO_APP 为官方 .NET 应用，DEBUG 和 RELEASE 为非激活模板。

```sh
for name in subviewport-touch touch-resize; do
  python3 -B parity/$name/run.py --mapped --engine "$ENGINE" --mono "$MONO" --official-mono-app "$MONO_APP" --logs "$OUT/$name"
done
python3 -B parity/macos_launchservices.py --debug-engine "$DEBUG" --release-engine "$RELEASE" --touch-pair "$OUT/subviewport-touch" --touch-resize "$OUT/touch-resize" --logs "$OUT/products"
```
