# Godot 4.8-stable · 导出应用的图形回归

2026-12-14，Apple M3 Max，基线 68f9bfcbb，锁定 Godot 6b1d9928d。官方普通版与 .NET 版验证无头行为。实际 GPU 窗口沿用[同提交可选引擎和模板](../stable-4.8-shortcut-context/inputs.json)。测试工程在临时目录加入同一套驱动，官方编辑器无头导出 Debug 与 Release。XR 原生夹具只加入本专项的两份测试包。

## 发现和修复

最初没有指定导出路由的编辑器试跑进入 preview，未计入验收。改为显式加载 simulator_acceptance.tscn 后，贴花和多表面材质的脚本都在根窗口上保留了 Kotlin 节点。直接退出引擎时场景树自动释放它们，应用在退出前核对生命周期时则发现 instances_alive 和 script_refs_held 各为 1。贴花还在无渲染设备拒绝时遗留未入树的 Decal。修复两份驱动，先判定后端，再创建节点，完成检查后释放渲染容器、独立节点和脚本。未修改绑定及计数门槛。

[无头入口档案](router.zip) 中 routed 为原始失败，fixed 为第一次修复。动画在不固定帧率时曾在 150 次循环内未播完。headless 与原双语探针一致，固定 60 FPS。四个正例退出 0，四个无设备强制请求退出 1，逐个核对真实命令行入口、七项回收和回调平衡。所有 GPU 动画使用相同的固定帧率。

## 覆盖

|工作流|后端与线程|每次帧数|画面检查|
|---|---|---:|---|
|XR 变速着色|Metal Mobile safe|6|关闭、错格式、全密度、半密度、空 RID、解除主接口。仅半密度改变条纹画面|
|材质和贴花|Metal Mobile、Forward+ 各 safe 和 separate|3|赋值、替换、清空。每帧核对三个 5×5 区域，验证旁边的发光贴花|
|多表面材质|上述四组加 OpenGL Compatibility 两种线程|6|基础材质、覆盖、拒绝、回落、重建前后和相邻面|
|空帧动画|同上六组|11|SpriteFrames 播放、动态清空、恢复，AnimatedTexture 原帧、相邻帧及透明像素|

[双语参考](pairs.zip)每组包含两份官方无头对照和两个非激活 GPU 窗口。[应用记录](apps.zip)含两档包的 LaunchServices 启动、点击、拖放、渲染、严格本地签名验证、库身份与回收。双语及两档应用在同后端逐帧核对 PNG 和解码后的 RGBA。运行中桌面发生变化的样本保留在独立目录，不计入通过数。未向系统发送指针事件。

共 17 组，官方无头 34 次，双语 GPU 窗口 34 次，应用窗口 36 次（含两次单击和拖放），逐帧核对 480 张图。两档各排除 429 份 Kotlin 源文件，PCK 摘要均为 ea8c1a1253fcded25c7c5899589dc9096c702b481c34f03f9392be23a3ad6f4b。XR 夹具在参考工程和导出工程分别编译，二进制摘要不同。两档应用各自核对包内夹具 UUID 与导出输入一致。

## 复跑

P 指向同批普通、Mono、Debug 和 Release 四份后台二进制，MONO_APP 为官方 .NET 应用。需已部署两档 Kotlin/Native 绑定。从仓库根目录运行。

~~~sh
set -e
D=$(mktemp -d)
export GODOT_KOTLIN_WAIT_QUIET=1
python3 -B parity/check_render_router.py --logs "$D/headless"
for m in mobile forward_plus gl_compatibility; do
  for thread in safe separate; do
    for c in xr-vrs-metal render-texture surface-material animation-blank; do
      if [ "$c" = xr-vrs-metal ] && [ "$m-$thread" != mobile-safe ]; then continue; fi
      if [ "$c" = render-texture ] && [ "$m" = gl_compatibility ]; then continue; fi
      python3 -B parity/macos_video_reference.py --case "$c" --engine "$P/ordinary" --mono-engine "$P/mono" --official-mono-app "$MONO_APP" --logs "$D/pairs/$m-$thread/$c" --renderer "$m" --render-thread "$thread"
    done
  done
done
python3 -B parity/macos_launchservices.py --debug-engine "$P/debug" --release-engine "$P/release" --render-panels "$D/pairs" --logs "$D/apps"
E=logs/development/stable-4.8-render-apps
(cd "$E" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_render_panels.py "$E"
~~~

## 限制

模拟的 XR 主接口在真实 Metal 设备上交付原生 rate map。尚需真机头显、Vulkan attachment、独立线程下 XR 脚本回调安全性及上游官方图形修复的证据。实体键鼠及系统对话框保留给独立桌面。未重新运行八阶段 CI。

[本机预检](preflight.log)显示有效签名身份 0，godot-kotlin 公证配置查询退出 69，GitHub CLI 认证退出 1。仍需 Developer ID Application 证书和私钥、可用的公证配置及私有仓库 Actions 读取权限。
