# 4.8-stable · 原生窗口与应用包的纹理测试入口

2026-12-18，基线 fb9f7100b。原有 13 条基础和 33 条扩展纹理检查加入 36 条整数纹理。窗口双语 run.py 和 macos_launchservices.py --compute-readback 都要求 82 条有序结果，八对等长传输与设备复用仍单独检查。所有 LaunchServices 运行模式在启动前均检查独立桌面声明。监控缺失、重复、超时、激活或退出失败立即停止。声明不能证明会话隔离，当前只有一个控制台登录，未启动任何系统窗口。

## 实测

- 本地 Metal 离屏编辑器，两语言 × 两线程模式，保留原始算法和修正算法各 328 项。原始版本通过表示重现已知异步末级错误。官方普通版及 .NET 无头进程、关闭设备的本地构建共八次对照，均未获得设备，不能算作官方窗口 GPU 通过。
- 另跑 12 组各 36 项整数纹理专项，包含原始 Metal、修正 Metal 和修正 MoltenVK。guard.log 为应用包脚本生成和监控拒绝单测。复验脚本另检查删除、重复、错误结果都被拒绝。

## 复验

项目根运行下列命令。BUILD 和 APP 与[整数读回](../stable-4.8-integer-mips/README.md)相同。输出目录须为新路径。归档目录运行 python3 -B verify.py 和 shasum -a 256 -c SHA256SUMS。

```sh
python3 -B -m unittest parity.test_window_mips -v
for version in before after; do
  extra=()
  if [ "$version" = before ]; then extra=(--expect-incorrect-mips); fi
  python3 -Bu parity/texture-async-mip-readback/headless_metal.py --editor "$BUILD/$version" --mono "$BUILD/$version-mono" --official "$PWD/tools/Godot.app/Contents/MacOS/Godot" --official-mono-app "$APP" --logs "$BUILD/combined82-$version" "${extra[@]}"
done
python3 -Bu parity/texture-async-mip-readback/integer.py "$BUILD" "$APP" "$BUILD/combined82-integer"
```
