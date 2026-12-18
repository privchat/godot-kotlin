# Godot 4.8-stable · 组合场景无窗口反例

基线 e7c1b71bd 加本批代码。官方 macOS 导出模板 Debug 和 Release 各 65 场景通过。另用本机 Metal 离屏修正模板，两个配置各跑 safe、separate，核对加载的库 UUID、摘要及应用内 PCK。每次实际创建和释放 19 个 Kotlin 实例，鼠标拖放从 (20,30) 到 (50,40)，键盘、双触控、菜单、GraphEdit 回调以及 106 行纹理记录通过。12 项窗口驱动测试通过。

四个离屏子进程均退出 1，检查器退出 0。仅临时副本以进程帧替代无显示器时不会触发的绘制等待，传入空图并在创建和释放 RD 显示组件的脚本实例后跳过 Dummy 不支持的纹理显示。要求真实窗口、截图、输入画面、菜单画面、RD 显示和 GraphEdit 画面六项明确拒绝，任何额外错误均不通过。没有运行 LaunchServices、原生窗口或实体输入。官方模板没有执行此离屏专项。

## 失败轨迹

logs.zip 内按尝试编号存档。1 等到 1800 帧上限退出 0，无清理结果，拖放位置截断为 (49,40)。2 强制提交帧后，Debug 读取空图中断清理并残留两个实例，Release 两次退出 -11。3 临时脚本空值转换错误。4 修复空图、触控清理及控件像素截断后，Release 缓冲输出仍被 STAGED_MIPS 插入。5 对组合测试副本启用逐行刷新，四跑通过反例检查。控件仅对距整数不超过 0.0001 的拖放值校正，未修改引擎坐标。没有证明强制绘制时底层崩溃根因或修复，仅排除了不支持的操作。原生窗口仍需独立桌面复验。

## 复跑

仓库根目录，需已有本地离屏模板和未占用输出目录。保留工作区既有 debug_store.kt 空白差异。

```sh
python3 -Bu -c 'import dev;dev.build();dev.build(release=True)'
python3 -Bu -c 'import dev;dev.export_macos();dev.export_macos(release=True);dev.export_macos()'
b=binding/build/metal-dec18
python3 -Bu parity/texture-async-mip-readback/bundle_control.py "$b/passive/roundtrip/removal/engine/bin" "$b/bundle-control-new"
python3 -B parity/test_window_mips.py
cd logs/development/stable-4.8-bundle-control
python3 -B verify.py
shasum -a 256 -c SHA256SUMS
```
