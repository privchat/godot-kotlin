# Godot 4.8-beta3 本地专项验收

此批在 macOS arm64 运行。各专项分别记录实际测量的版本和产物。十步回归、双导出包实跑及 GitHub 同一提交的验收另列。 [专项结果](scope.json)

| 工作流 | 实测结果 |
| --- | --- |
| CodeEdit 导航 | 局部类遮蔽外层同名类时，类型注解与安全转换均跳到局部声明。六个正例和两个拒绝通过，磁盘内容保持原值。 [旧版](navigation-before.log) · [修复后](navigation-after.log) |
| CodeEdit 补全 | 已闭合反引号参数的 Unicode 标点、空格、表情、首尾已有分隔符及数字开头的词段在替换、合并和撤销中保持正确。五个新增工作流及十六个原有工作流通过。 [新用例](completion-after.log) · [回归](completion-control.log) |
| 远程调试 | 九处判断改用词法分析区分真实调用和注释或字符串。四个漏停点复现后修复，十组原生执行的结果及副作用顺序相同。七项真实远程调试共命中 42 个停点。 [原生对照](debug-native.json) · [真实引擎](debug-combined.log) |
| 文件和传输 | Kotlin 与官方 C# 在 FileAccess、StreamPeer、PacketPeer 上核对复合键、值类型和对象身份。显式 owner 管理引用和生命周期。 [54 个复合键](../beta3-p0-compound-math-packed/scope.json) · [类型元数据](../beta3-p0-serialized-dictionary-metadata/scope.json) · [对象及脚本](../beta3-p0-owned-serialized-dictionaries/scope.json) · [复合键内对象的别名及所有权](../beta3-compound-key-objects/result.json) |
| 整数容器 | 窄整数二维数组与平面整数键值族通过 Kotlin、C# 和实际 Inspector，包括新生成的一百零五组方法与导出属性，及官方 SDK 的可空 ULong 能力边界。[行容器](../beta3-p0-integer-container-families/scope.json) · [平面字典](../beta3-p0-all-flat-integer-dictionaries/scope.json) · [24 种嵌套字典](../beta3-p0-nested-integer-groups/results.json) |
| 编辑器脚本 | 在两个实际场景通过命令面板执行和取消，核对场景所有权和实例清理。 [C# 和 Kotlin 对照](../beta3-p0-editor-script-command/scope.json) |
| 关联工作树 | 118 个用例覆盖单文件大小写和 Unicode 等价改名、一级父目录创建、工作树恢复与拒绝。回滚保留已暴露的空目录并告知用户。 [命令、源码及日志摘要](../beta3-p0-folded-linked-renames/results.json) |
| 已打开的文本标签 | 实际编辑器对同名不同路径的文本就地刷新，覆盖连续撤销及重做、取消、其他脏标签、CRLF 和时间戳。14 个编辑器用例及 17 个预检用例通过。[专项记录](../beta3-p0-linked-text-tabs/results.json) |
| HTTPS 仓库凭据 | 在本机 IPv4、IPv6 和带接口的 IPv6 上，通过真实编辑器验证仓库级凭据选择以及匿名代理。核对同主机兄弟仓库和其他主机均无法选中目标助手。 [编辑器结果](https-editor.json) · [Git 对照](https-git-control.json) |
| GPU 门禁 | 普通无头 API 和视频工作流通过。显式要求 RenderingDevice 的两项检查在无头模式均以 1 退出。 [视频](video-no-device.log) · [MultiMesh](multimesh-no-device.log) |

最后一次复验使用提交 `504bb43e` 对应的原生库。CodeEdit 的六个准确跳转和两个拒绝全部通过；远程调试命中八次预期停点，游戏及接收端都以 0 退出。[导航原始日志](frozen-navigation.log) · [调试器记录](frozen-debug-contract.log) · [逐项结果及库摘要](scope.json)

## 复验条件

独立图形会话应使用锁定编辑器和真实 RenderingDevice，分别运行项目内的 `res://scene/api_probe.tscn` 和 `res://scene/video_stream_virtuals_probe.tscn`。选择设备支持的渲染后端，给引擎传入 `-- --require-rendering-device`。API 场景核对 Kotlin 写入的逐实例 2D／3D 变换、颜色及自定义分量。视频场景通过绑定的播放回调交付纹理，核对 VideoStreamPlayer 在独立 SubViewport 中绘制的两帧像素。两者均需退出 0 并保留各自的读回标记。

GitHub 工作流从工具锁验证三个官方归档和十个 Analysis API 依赖，执行十步无头验收。成功时保留两个可执行应用归档、输入锁、逐步日志及 SHA-256 清单。本地已实测输入预检、有效包及错误提交、运行、重试次数或归档摘要的拒绝。取得候选在 Actions 上的运行记录后，使用 `python3 parity/verify_ci_artifact.py <下载的归档> --digest <Actions公布的摘要> --repository privchat/godot-kotlin --commit <完整SHA> --run <运行ID> --attempt <尝试号>` 在含该提交的仓库复核。 [真实输入预检](ci-preflight.log) · [本地归档夹具](ci-packet-fixture.log)
