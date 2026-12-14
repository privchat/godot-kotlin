# 2026-12-15 · 裁剪与旋转后的原生提示框（未通过）

基线 579f0116f。官方 4.8-stable Kotlin 与 C# 无头均通过。旋转 90° 后在裁剪区内显示提示，越界后消失，关闭裁剪后可命中，隐藏后消失，恢复后重新创建。自定义提示验证文本、实例身份和销毁。默认提示验证翻译回调局部坐标 (10,10)、(75,15)、(20,20)。早期驱动误将翻译回调用在自定义提示上，按 viewport.cpp 的默认 Label 分支分开检查后执行两轮。

[原始记录](windows.zip)中 before 为旧版非激活构建，Metal Mobile 与 Forward+ 在 separate 模式下 Kotlin 和 C# 均退出 11。after 使用[关闭同步补丁配置](../stable-4.8-shortcut-routing/inputs.json)，上述四项均通过。共 11 组有效，33 张图与 C# 对照一致。

**after/safe-kotlin-mobile 未通过**。监视器发现窗口激活，前台改变，指针位置未变，子进程退出 15。原驱动未停止整批，后续结果仅供诊断。现已修改 passive_tooltip_matrix.py，激活、缺失或重复观察记录均立即停止整批。该修改已离线重放，尚未证明能防止首次激活。需先排查启动激活来源，在独立图形会话重跑。官方 macOS display_server_macos.mm 的 show_window 在 no_focus 判断前调用 activateApplication，未启动官方可见窗口。

离线复核可运行 `python3 -B parity/clip-hover/verify.py logs/development/stable-4.8-clip-hover` 和 `python3 -B parity/clip-hover/test_guard.py`。复核成功表示能复现记录中的失败。
