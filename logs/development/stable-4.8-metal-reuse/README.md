# 2026-12-18 · 同设备双纹理重复更新

基于 93e850f7c 与本次探针。Apple M3 Max，4.8-stable 6b1d9928d，沿用[双档模板和四补丁构建](../stable-4.8-metal-packed-pairs/README.md)。运行 python3 -B dev.py build 和 build-release 后依次执行该记录的 tail_pair.py、export_metal.py，日志分别在 logs.zip 的 product-pairs 和 exports。编辑器对照使用 before、after 及对应 Mono 版，使用相同离屏入口，只有 after 加入 mip 范围修复。没有运行官方原版图形窗口。

一次调用保留同一个局部设备、同两张纹理和回调。3673×12 单层与 257×129 九级 RGBA8 同为 176304 字节。六轮分别更改两端首尾字节，交替请求顺序，逐轮核对回调计数和同步复读。释放纹理及设备后逐字节对比 12 份快照。两个语言和 safe、separate 下，修正前每次正确 6/12，修正后 12/12。Debug、Release 导出各两种模式，包内共 48/48 正确。稳定复现的错误仅作为负对照。保持原有八对新建设备检查、13 种 mip、设备禁用、计算、绘制和在途退出检查。

归档复核执行 `shasum -a 256 -c SHA256SUMS` 和 `python3 -B verify.py`。preflight.log 只有一个图形登录会话，可用签名身份为零，godot-kotlin 公证配置查询退出 69，gh auth status 退出 1。未验证发行签名、公证和远端 Actions。导出包签名自检仅用于本地运行。
