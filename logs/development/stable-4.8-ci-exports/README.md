# Apple Silicon 双档包核对

2026-12-14，代码基线 51e99d713。复验了[现有 Debug 和 Release 产物](../stable-4.8-inspector-unique/README.md)。本记录仅覆盖本机打包和归档验证。同期从 51e99d713 启动的八步回归另行记录。

[产物校验器](../../../parity/verify_ci_artifact.py)在外层 Actions 摘要、工具锁和步骤日志核对后，打开内层两个应用 ZIP，逐项核对可执行权限、大小、arm64 Mach-O 文件头、绑定库及 PCK 的 SHA-256。要求导出配置和模板归档匹配，两档项目状态、场景清单与 PCK 相同，动态库摘要和报告中的 UUID 不同。每档至少 65 个独立场景，结果与清单一一对应，并检查所有清理计数、回调平衡与进程退出。未替代 macOS 代码签名验证。

[本机应用实测](real.log)使用同一个产品核对函数。两份应用各 65 个场景通过，交换两个 ZIP 后因 Debug 可执行文件大小不符被拒绝。包内 PCK 与库摘要可与上次打包的 headless.zip 中两份导出报告交叉核对。重新压缩时 ZIP 自身摘要可以变化。[七项测试](tests.log)另覆盖大小相同但绑定库不同的替换、PCK 不符、重复场景、残留回调、异常退出和项目状态不一致。

[预检](preflight.log)有效签名身份为零，公证配置 godot-kotlin 查询退出 69，GitHub CLI 登录检查退出 1。需要 Developer ID Application 证书及私钥、有效公证配置和私有仓库 Actions 读取授权。取得授权后，按目标提交、运行 ID、尝试编号和服务端摘要调用 verify_ci_artifact.py。未验证远端十步运行。

## 复验

先确保本机两档导出及日志来自同一轮，再在项目根目录执行。

```sh
set -e
out=$(mktemp -d)
ditto -c -k --keepParent binding/build/macos/KotlinPreview.app "$out/debug.zip"
ditto -c -k --keepParent binding/build/macos-release/KotlinPreview.app "$out/release.zip"
python3 -B parity/check_local_exports.py --debug "$out/debug.zip" --release "$out/release.zip"
python3 -B -m unittest -v parity.test_ci_exports
```
