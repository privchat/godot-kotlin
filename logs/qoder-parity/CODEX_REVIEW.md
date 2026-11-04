# Codex 持续评审记录

## 2026-11-04 22:10：eb73de1 / bf08f1b 独立临时副本复现只读工厂误判

整轮成功最终回复已见、停止生成消失、工具结束。临时副本/private/tmp/codex-kotlin-review-2yeq2bni仅运行generateScriptTables，未改生产。原generic工厂直接赋值被正确拒绝；改成object Fake { fun listOf(): List<RefCounted> = rawFactory<RefCounted>() } 后pack=Fake.listOf()却生成成功(exit0)，编译副本0个owning factory，rawFactory<T>()=mutableListOf<T>()和appendRaw<T>(xs,value)里的MutableList<T>操作原样保留。classifyWrite约1270把任何限定名的listOf/readOnlyBuilders当安全标准工厂，不查真实调用绑定。run中pack=Fake.listOf();appendRaw(pack,fresh);fresh.release();return fresh.isAlive没有任何新增后属性读取，原始容器无claim钩子，仍是原危险窗口。此处独立证明的是生成器错误放行及未改写副本，未编译/执行整只native库；要求Qoder补端到端红绿。

输入/生成副本/成功日志已存logs/qoder-parity/codex-c-qualified-readonly-{input.kt,generated.kt,.log}（实际日志名codex-c-qualified-readonly.log）。此反例表明只读接口类型不是对象不可变的证明，接受函数返回List/Map也不能仅凭返回类型排除可变原始来源；需正确符号/来源证明或保守拒绝危险绑定。已修普通scalar/factory案例不重做。

## 2026-11-04 20:15：67a5a7f 已覆盖工厂子集，C仍是可触发可靠性缺口

已见392522c最终成功回复、停止生成消失且工具结束。认可已改写工厂的容器变更/视图和detach子集及日志，原不读属性窗口在这些工厂上有正例。C保持未完成是正确口径，但不能把仍可接受的危险输入留着推进#66：factoryEdits:615跳过点前缀，kotlin.collections.mutableListOf及import alias/::工厂/外部返回值可得到原始容器；rebind:82–103包一层共享backing只保证读写数据可见，不使原始别名变更调用wrapper hooks，不能声称对象身份保留。直接rawAlias.add(fresh);fresh.release仍可在getter前死亡。要求C先可靠处理或拒绝危险绑定并保留旧字段/票据，补原始别名实际负例。

另标准Kotlin语义回归：factoryEdits按标识符全文件替换/拒绝而无符号解析，普通非导出ArrayList/HashMap辅助代码被全局拒绝；val xs:ArrayList<Long>=arrayListOf()被改成返回MutableList的OwnedContainers.listOf后不再类型正确；用户同名工厂/局部函数也可能被误改，限定名又漏过。要求语义解析/受影响数据流限定，普通帮助代码保留类型、绑定来源与别名语义；与原统一TODO P1一致，不扩大只按拼写禁用标准Kotlin。

## 2026-11-04 18:40：833a7c0 标量写入改善，容器别名仍未闭合

已见bf12529最终成功回复、停止生成消失且工具结束。认可生成setter使标量/容器整体替换先take→field→install，w2-clear/w2-swap/self及重入异常路径有日志；56场桌面通过日志非独立复跑。仍拒绝#62全面关闭：ExportedRefs.kt:31–36明确可变容器仅下一次getter settle，export_holder.kt:283–314 w3-list/map在alias.add/put后特意先读pack.size/styles.size，再fresh.release，主动触发补票，掩盖原写入窗口。若移除这次属性读取，alias.add(fresh);fresh.release()在方法返回前会使新元素死亡，getter事后无法复活；alias.remove后不读属性则旧票据同样滞留。要求把顺序改成直接释放/观察再读property，并补iterator/subList/Map.Entry修改等受支持别名；读时对账不是变更时拥有。发送一条限定认可与剩余缺陷反馈，先补容器再推进#66。

## 2026-11-04 16:45：P0-2 / d36c058 仅派发边界缓解，不能关闭原要求

已见79f1289对应最终成功回复、停止生成消失、工具结束。读PropertyRefs.reconcile与siCall出口，以及新增k组与56场日志。认可宿主存活且一次派发已结束时清旧租约/取新租约的改进，原即时字段所有权尚未实现：KotlinScriptProperties.kt:504–508明确只在派发末尾对账；KotlinScript.kt:1506–1523的出口钩子不能观察赋值瞬间。export_holder.kt:104–109原样保留style=fresh;fresh.release()后悬空，本身就是该窗口的现成负例；同一方法内style=null后检查旧A，仍会活到出口。跨调用别名或另一脚本修改目标也不保证目标当前派发出口被触发。

反馈要求NEXT_TODO该项恢复未完成/拆已验证子项，不把“立即”重定义为“派发返回前”。补写入时的通用所有权路径（生成访问器/委托/编译器改写及容器变更策略），不手写各样例setter；验收在同一方法内部而非GDScript调用返回后观察A立即失效、B释放创建凭证后仍活、重入/异常和List/Map别名修改。完整闭合前不据该提交推进下一P0。无生产文件修改、未独立复跑。

## 2026-11-04 15:50：P0-1 / c3ad857 桌面范围评审

已见原对话最终成功回复（收尾20fd96a），停止生成消失且工具结束。读callGenerated先bind/receiver后returnSlot、proc后markConstructed及finally释放；复查walkIndexed/readDictionary逐次markConstructed重新武装，避免本批引入后已修的粘性released泄漏。核对before/negative/after：错类与死对象无返回槽；错误hash的debug重入另计；正常与引擎CallError各析构一次；回退顺序负例failures=19；object_list回归负例及修复日志；56场check日志。认可原未构造返回槽缺陷在该桌面范围关闭，非独立复跑，不扩大为全调用点绝对安全或跨平台新版本验收。

下一条继续#62导出资源Kotlin直写所有权：即时归还A，换B后释放调用方凭证仍跨帧有效，清null归还B，List/Map替换和可变别名路径，随后构建失败一致性、override语义、逐成员清单与跨平台探针依统一清单。旧平台指纹保持待更新；不重复发送整份清单。

## 2026-11-04 14:20：整轮结束，统一清单与评审正式送达

原可见任务B7b最终回复已见（6092e0d、收尾0d69977），停止生成消失、工具均结束。通过cua_repl真实paste发送一条汇总，已确认消息进入原对话且停止生成重新出现；未排队、未插话。NEXT_TODO正式交接，要求完整读取并按现有证据去重同步TODO/矩阵/STATUS，先P0修复后按统一路线持续推进。

发送前复核仍存在：NodeAccess.kt:390–408未构造返回槽析构；KotlinScript.kt:1519–1529以siSet为唯一PropertyRefs租约写入通道，Kotlin字段替换绕过旧租约；生成器1985/2070仅显式open，漏override默认开放语义；逐成员覆盖清单与摘要缺口；export_probe未入共同PROBES；dev.py:137–160库先替换、符号后删除复制导致失败时部署不一致。六项均要求真实正负例与清理，不重复已修项。

B7a b07d991和B7b6092e0d已有代码/日志评审：编辑器旧inode与新进程新映像、就地Copy签名页SIGKILL负例及恢复证据；B7b桌面56场日志通过。仅认可限定机器通道，不等于GUI/移动/新Release产品验收。声明行号/参数不等于业务执行行和任意局部变量；接口不可达不能删除断点/单步产品需求，要求最窄引擎桥或可复现IDE路径。MethodInfo内联Variant默认参数ABI已核对，未误报为指针数组。以上日志核对非Codex独立复跑。

最新用户授权：系统异常失败且停止生成消失、旧工具结束时直接在原对话重试，不等待失败轮最终回复。正常执行仍只读。此前异常已重试恢复，未切换账号/付费模型。

## 2026-11-03 10:53：额度中断，待恢复后整轮结束再反馈

Qoder 可见界面提示“今日当前模型免费使用次数已用尽”，当前模型 Qwen3.8-Flash。停止生成已消失，但这是额度中断，并未确认本轮最终回复；未发送/排队消息，未切换模型、启用 Credits 或另起 CLI。HEAD 为 B3 `9b413ae`，B4 工作树未提交。桌面 api-probe 已见 failures=0/exit=0；iOS JSON 的七场含 api_probe，failures=0、七项清理归零。export_probe 仍未进 iOS。以上是日志核对，非独立复跑验收。

待本轮真正结束后统一反馈的代码发现：

- P1：NodeAccess.kt:390–408 先申请未初始化返回槽，再在 try 内执行 method()/objectOf()；错误 hash、错误类、死对象会在引擎构造返回 Variant 前抛出，finally 却无条件 variantDestroy。Marshalling.kt:280/291 没有初始化状态保护。需先解析 bind/验证接收者，再申请返回槽，或准确跟踪构造状态；补可重复负例，确保 lookup/receiver 拒绝不析构未构造槽，正常调用/引擎拒绝各恰好析构一次。当前负例偶然不崩不证明内存合法。
- B3 属性所有权仍需补：PropertyRefs 只由 siSet 接入，原始 Kotlin 字段写入绕过。除了已记下的借用值直接写入会失效，还需验证“引擎 set 安装资源 A → Kotlin 将该字段清 null/换 B”即时释放 A 的旧租约；现有 g 组没有覆盖这一方向。资源容器同理。不能以宿主最终销毁归零替代属性替换语义。
- 覆盖率报告目前按类给跳过原因计数，不是每个跳过方法/属性的具名清单；矩阵 1.16 的逐成员要求仍需核实。B4 曾出现的 JSON 字段误读、资源返回悬空与裸 reference/unreference 生成已由 Qoder 自行修正/排除，勿重复催修旧稿。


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
