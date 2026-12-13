# 4.8-stable 可选 Metal 引擎组合与双档应用

在 godot-kotlin `bd2ffe009` 上加入本次验收驱动。锁定 Godot `6b1d9928d`，Apple M3 Max。普通版、Mono 版、Debug 和 Release 模板的源码差异逐字节一致。官方发行包、工具锁与项目的标准导出预设没有更改。

## 补丁组合

[组合工具](../../../parity/metal_profile.py)使用临时 Git 索引和对象目录读取锁定提交。16 份补丁包含后台窗口、进程内输入、菜单、悬停、子视口、RD 纹理、贴花、动画纹理与 VRS。RD 纹理队列补丁已在渲染线程退出后交还设备，不能再叠加 render-thread-device-shutdown。两者在 rendering_server_default.cpp 修改同一处。

从干净目录和有本地改动的锁定目录分别生成，结果与四份实际构建差异相同。错误 HEAD、已存在的输出文件均被拒绝。请在干净的引擎构建副本上使用以下命令。

```sh
python3 -B parity/metal_profile.py "$ENGINE" "$OUT/profile.patch"
git -C "$ENGINE" apply --check --whitespace=error-all "$OUT/profile.patch"
git -C "$ENGINE" apply "$OUT/profile.patch"
```

在引擎副本内用 `BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=editor metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 -j5`。Mono 添加 module_mono_enabled=yes。两个模板分别用 template_debug 和 template_release，均为 -j4。后台观察器只在测试进程中启用被动模式，记录未激活、前台应用和系统指针位置未变。

## 实跑范围

[16 组结果与哈希](summary.json) · [逐次日志、对照脚本及原始帧](evidence.zip) · [校验值](SHA256SUMS)

| 工作流 | 组合引擎窗口 | 缺陷对照窗口 | 官方无头 |
|---|---:|---:|---:|
| RD 绑定清空、材质、替换拒绝、体积、图像通道、部分 mip | 48 | 48 | 0 |
| 异步 mip 读回 | 4 | 4 | 0 |
| 贴花、动画空帧、合成器回调、视频、Metal VRS | 18 | 0 | 16 |
| 总计 | 70 | 52 | 16 |

每组驱动退出 0。缺陷对照要求复现对应的旧行为和限定诊断。六组 RD 交付同时跑 safe 和 separate 线程，合成器用 separate。VRS 只跑 Mobile。视频官方无头只跑 C#，其他三类双后端和 VRS 均有官方 Kotlin 与 C# 无头行为对照。官方无头不计作 GPU 画面。独立渲染线程仍是实验功能。

## 应用交互和纹理交叉验证

[两档产物](apps.json) · [双语参考](pair.json) · [菜单负例](before.json) · [逐帧和生命周期](check.json)

额外复跑 4 个菜单负例窗口、4 个双语参考窗口和 4 个 LaunchServices 应用窗口。负例均按预期退出 1，重排后错误触发了禁用项。两档应用均使用官方编辑器和后台模板导出，绑定 UUID 与[上批标准包](../stable-4.8-menu-bar-tooltip/exports.json)按档一致。模板包的 PCK 相同。每窗创建并释放 8 个脚本实例，双档导出退出无孤立名称。

在先前点击、拖放、触摸、快捷键和菜单检查后，应用直接运行[共用纹理逻辑](../../../parity/rd-partial-mips/readback.gd)。对 8×4 二维图和双层数组，验证两级及四级 mip 输入、读回字节与尺寸、采样、替换时句柄稳定、解绑以及四份源 RID 回收。部分链按基础层读回，完整链读取全部层级。每窗三幅交互图与两幅纹理图共 20 张，逐张与对应后端的双语参考结果一致，纹理还要求两种线程模式一致。对归档副本中的 Release 完整链 PNG 追加一个字节，校验因摘要不符失败，恢复后重新通过。

```sh
python3 -B parity/macos_launchservices.py --gpu-readback --debug-engine "$DEBUG" --release-engine "$RELEASE" --logs "$OUT/apps"
python3 -B parity/menu-bar-tooltip/verify_apps.py --gpu-readback "$OUT"
```

后一个命令还需要按[菜单动作](../stable-4.8-menu-actions/README.md)生成 before 和 pair，并按[部分 mip](../stable-4.8-rd-partial-mips/README.md)生成 rd-partial-mips。pair 和 RD 修复档使用本组合引擎。解压 evidence.zip 后亦可直接复核。本轮未重跑完整无头 CI。

## 发布条件

预检仍为有效签名身份 0，公证配置 godot-kotlin 缺失（退出 69），GitHub CLI 认证退出 1。正式签名、公证与远端 Apple Silicon CI 需 Developer ID Application 身份、公证凭据和仓库 Actions 读取授权。后台事件不能证明实体操作。真机 XR 与 Vulkan 附件格式仍需对应设备。
