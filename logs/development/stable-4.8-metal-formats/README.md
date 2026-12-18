# Godot 4.8-stable · 纹理分级读回格式

基于 7f2be7d1a，Apple M3 Max，源码 6b1d9928d。沿用[离屏 Metal 构建与测试命令](../stable-4.8-metal-reuse/README.md)，先运行 python3 -B dev.py build-release 构建并部署 Debug 和 Release。before 保留原始异步范围算法，after 加入 texture-async-mip-extent。两者均为本地构建。未开启官方应用窗口。

## Kotlin 用法

持有创建线程上的 LocalRenderingDevice，在本地队列空闲且独占时，从 GodotScript 调用 `owner.readStagedMipChain(this, texture, layer)`。要求源纹理允许 CAN_COPY_FROM，单采样。方法按 mip 逐层复制到单级临时纹理，提交并同步等待，返回紧密排列的 PackedByteArray，调用者继续拥有源 RID。用于需要准确数据的离线处理或低频快照，避免在每帧调用。返回原始字节，不进行颜色或浮点转换。

## 新增格式与单层字节数

双层数组，每层 16×4、8×2、4×1、2×1、1×1。未压缩共 87 个像素。BC3 按各级独立向上取整，共 9 个块。

| 格式 | 字节 |
|---|---:|
| R8_UNORM | 87 |
| R8G8_UNORM、R16_SFLOAT | 174 |
| R8G8B8A8_SRGB、R16G16_SFLOAT、R32_SFLOAT | 348 |
| R16G16B16A16_SFLOAT、R32G32_SFLOAT | 696 |
| R32G32B32A32_SFLOAT | 1392 |
| BC3_SRGB_BLOCK | 144 |

Kotlin 和 C# 用相同数据走原生同步与直接异步路径。两种渲染线程模式下，十种格式原始异步路径更新前后均复现不一致，应用范围修正后与同步结果相同。仅 Kotlin 额外调用逐级接口，在两种引擎上检查逐字节相等、旧快照不变和无效层拒绝。覆盖双层二维数组，未验证新增格式的三维纹理和其他 GPU 驱动。

双档本地修正模板各跑 safe 和 separate，新增 40 项格式检查和既有 52 项 mip 检查通过。4 次在途退出和 2 次禁用设备对照通过。logs.zip 含编译部署摘要、双语 product-pairs、独立计时检查与 exports 产品记录。归档目录执行 `shasum -a 256 -c SHA256SUMS` 和 `python3 -B verify.py`。官方窗口、发行签名、公证和远端 CI 未覆盖。
