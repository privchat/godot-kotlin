# Codex 持续评审记录

## 用户最新监督规则（2026-11-03，覆盖此前插话记录）

必须等 Qoder 当前整轮处理完成后再发送评审和指派任务。执行中只读检查代码与日志，不发消息、不排队、不插话、不停止生成、不重启会话；上下文压缩、工具执行和测试等待都属于尚未完成，等待时间长也不构成打断理由。只有明确出现本轮最终回复、停止生成消失且工具结束后，才汇总为一条反馈：有问题让其修，闭合后再指派下一批。不确定是否结束则继续等待。本规则已同步持续检查设置。

用户于 2026-11-03 授权：在 Qoder 桌面现有“Godot Kotlin 长期维护”任务中监督后续实施，每批评审代码与验收，发现问题直接让其修复，不另开隐藏执行会话。

- Qoder 对话：a81c49f9-23c4-461e-bccd-5f184f7dd2d8。
- 当前聊天持续检查已启用，automation id：qoder-kotlin-c，间隔五分钟。执行以工具返回的运行状态为准。
- Qoder CLI dbdbf129-563b-4fab-9279-396b6fc89346 已取消并确认进程退出；不恢复它，不并行修改生产代码。

## B1 / fea9b4b

已读提交与关键源码，检查桌面48场与 iOS 5场日志。认可实际覆盖：StringName 参数/返回/发射，GodotObject 参数/返回/对象容器、类型化 Array[Node2D] 参数、Resource 上信号 target 放宽。未单独重复运行整套相同测试；没有据此宣称全 API 或全平台对等。

需校正（已发送到 Qoder 桌面对话，最初为排队消息，后续检查其是否被消费）：

1. 矩阵 1.13 声称 Callable/StringName 容器元素已支持，但生成器明确拒 List<StringName>/List<Callable>。将状态改为准确子集，保留待办。
2. 矩阵 C# 绑定生成器来源须对本地 modules/mono/editor/bindings_generator.cpp 和 Godot.SourceGenerators 核对，不能将“SourceGenerator 从 extension_api.json 生成全部绑定”当已验证事实。
3. Godot.instantiate("Object") 仍返回 Node 包装器，但原生 Object 非 Node，类型承诺不成立。需要类型正确的工厂分类/返回值和负例；非本次已关闭项。

## B2 / 在途 member 回退

已读 siGet/memberHandleAnswer/variantWriteObjectMember 与 member_probe。尚未验收，不要提前打勾。

已向可见对话发送：

- member_probe E 组 connect 返回 Error，OK=0，应比较 ==OK，不能按布尔真值判断成功。
- Signal.disconnect 返回 void，不能赋值 dropped 后再断言；直接调用后断言 is_connected==false。
- 补跨帧 Callable、宿主死亡后的 is_valid/调用拒绝、同节点 set_script 换装后旧标准句柄的行为，并与引擎标准 ObjectID+方法名语义对齐。不要把 is_null 与 is_valid 混同。
- 计划中的 bind 尾参/CONNECT_PERSIST 需要实际断言；机器方法列表不等于 Connections 面板鼠标交互验收。

待 Qoder 修复、完整桌面回归及 iOS 新探针结果后复查。它正在上下文压缩时不要反复插话中断；消息排队后在合适边界确认接收。

## 心跳跟进 2026-11-03 03:32（Asia/Shanghai）

HEAD 仍为 fea9b4b，B2 未提交；代码在继续修改，尚无新验收结果。评审消息此前持续排队，本次已在 Qoder 可见界面点击“插话”，确认消息进入当前对话（队列消失），等待它处理并复验；未重复启动编译，也未修改生产代码。connect/disconnect 两处错误在发送时仍存在，后续重点核对是否真正修正。

## 心跳跟进 2026-11-03 03:37（Asia/Shanghai）

评审消息已在当前可见对话中；Qoder 仍在运行，工具活动显示正在新增 member_store_b.kt，为换装/句柄用例继续实施。HEAD 未变，尚无 B2 完成或新验收证据；connect/disconnect 修正仍待核对。未打断工具、未重复催促、未并行构建。

## 心跳跟进 2026-11-03 03:42（Asia/Shanghai）

已核对 E 组真实改为 connect 返回值 ==OK，disconnect 直接调用后检查未连接。J/K/L/M 已补跨帧、死亡宿主、同节点脚本换装、bind 与 CONNECT_PERSIST 用例。Qoder 正在构建并读取 /tmp/member_probe.log 修正计数断言；日志仍有 MEMBER_FAIL，故本批未验收、未打勾。对计划内开发中的失败不重复打断，等待正式全回归与 iOS 证据。

## 心跳跟进 2026-11-03 03:47（Asia/Shanghai）

B2 的正式 member-probe 已为 failures=0，/tmp/check_b2b.log 有49场 passed 且无 FAILED；此前 /tmp/member_probe.log 是旧失败日志，不可混作新结果。已读新 siGetMethodArgumentCount，签名与当前头文件 typedef 相符。引用唯一凭证、宿主身份校验与 RefCounted 工厂清理未被回退。矩阵已更正 C# 绑定生成来源及不支持 Callable/StringName 容器元素的口径；其“导出属性元数据双向”用词仍需最终核对（当前实际主要为方法/信号元数据）。Qoder 正在处理文档，尚未提交B2，也尚无B2 iOS/GUI实测新证据；不提前验收整批，不打断合理工作。

## 心跳跟进 2026-11-03 03:52（Asia/Shanghai）

B2运行时限定范围复核通过：/tmp/check_b2c.log桌面49场；/tmp/ios_b2c.log及ios-probes.json六场（新增member_probe）均failures=0、清理七格全零、Callable创建释放平衡。已读construct新增Node原生类型检查与creation_smoke(Object)拒绝负例，认可工厂类型承诺修复。GUI Connections真实连接与存盘重开未验证，CONNECT_PERSIST当前仅flag断言，不能关闭持久化条目。已在可见对话排队发送认可范围、矩阵1.13“导出属性元数据”用词纠正、STATUS仍未开始需更新，要求提交后继续B3，不等用户继续。等待排队消息消费和正式提交。

## 心跳跟进 2026-11-03 03:57（Asia/Shanghai）

Qoder 仍在合理整理B2文档，矩阵现已明确仅机器侧完成，并保留GUI真实连接/保存及bind尾参进SignalArgs缺口；HEAD尚未推进。上次复核补充仍在可见队列，未重复插话打断。重点待闭合为正式提交、STATUS当前状态更新、1.13导出属性措辞校正，随后B3。无新的生产缺陷或需用户操作的阻塞。

## 心跳跟进 2026-11-03 04:02（Asia/Shanghai）

B2 已正式提交39fbec2，工作树干净（写入本条前），STATUS已切到B3，矩阵1.13已改为方法/信号元数据，不再声称@Export已支持。GUI/持久化与bind尾参缺口仍明确保留。已在提交边界送达排队复核消息，要求接续B3；持续检查任务提示已同步新基线，不再重复催修已关闭问题。B3重点待核：资源属性真实强引用和旧值替换/null/销毁回收、非法写入原子性、Node属性存盘路径解析、容器与占位实例一致性。暂无需用户操作。

## 心跳跟进 2026-11-03 04:07（Asia/Shanghai）

口径修订提交e63f5e1已落，B3进入进行中；Qoder正在查对象失效与Variant实现，未出现新阻塞。已在同一可见对话排队给B3验收前置：Resource属性/容器元素须真实持有，替换/null/重复赋值/非法写入/宿主换装回收；Node引用必须销毁旧场景后重建并指向新节点；占位实例/UndoRedo/revert与运行态一致；CONNECT_PERSIST要保存后销毁重开再发射，不能仅核flag。未打断研究工具、未并行编辑或构建。

## 心跳跟进 2026-11-03 04:12（Asia/Shanghai）

B3仍在上下文整理阶段，尚无生产改动/新验收。界面无正在运行的构建工具；将已排队的B3前置验收通过“插话”送入当前轮次，确认消息进入对话。未新增重复要求、未重启隐藏CLI、未并行修改生产代码。继续等待具体实现后审阅。
