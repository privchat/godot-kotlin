# Qoder 后续统一 TODO（2026-11-03）

用户要求：按此清单持续完成 Godot Kotlin 对标 C# 的语言集成、开发与发布能力；自行按依赖实施，不每批询问下一步。此文件是 Codex 的交接清单；由 Qoder 接收后同步进根 TODO.md、能力矩阵及 STATUS，不覆盖既有证据，不并行修改生产文件。

送达状态：**已于2026-11-04 14:20（Asia/Shanghai）本轮结束边界正式送达**。已见B7b最终回复、停止生成消失及工具结束后，Codex通过cua_repl真实paste发送一条统一清单与六项评审；原对话已显示消息并恢复生成。交接HEAD为0d69977。勿重复发送本清单；后续核对Qoder同步根TODO/矩阵/STATUS及逐项修复。运行中不得排队、插话或停止生成。

## 基线与执行规则

- [x] B1 fea9b4b、B2 39fbec2、B3 9b413ae、B4 46ff262 已提交。限定覆盖为：脚本/信号基础、对象与部分容器导出、9 类成员面、171 方法、90 属性。不是全部 C# 能力。
- [x] 已核对桌面51场及 iOS7场日志；iOS含 api_probe，不含 export_probe。日志通过不等于 Codex 独立复验。
- [ ] 接收后先检查 HEAD/工作树及当前 B5 进度，保留在途合法实现。已完成项核验证据后跳过，不能重新从头做。
- 每批实现→真实正例/负例→必要回归→更新矩阵/STATUS→本地提交，然后自动接续下一批。整体持续推进不等于一次超大提交。发现可靠性缺陷先修；不删判据换绿。
- 唯一引用凭证、当前脚本 incarnation 身份、正确工厂清理不可回退。GDExtension优先；真实接口缺口再考虑最窄引擎补丁。
- 公共运行时/生成器变更跑桌面全回归和相关 iOS 探针。真实运行、编译、GUI、Release分别记证据。缺标记/非零退出/意外错误/清理未闭合均失败。
- 依赖准备与可逆本地操作已授权；不得购买订阅、使用付费 Credits、改账号、推送或发布外部服务。设备/签名只阻塞对应项，继续其余工作。

## P0：先关闭可靠性与验收缺口

- [x] **返回槽构造状态**（已闭合@2026-11-04，提交 `c3ad857`、构建 `80fc259ec5190dbf`）：NodeAccess.kt callGenerated 原先申请未初始化 Variant，try 内 method()/objectOf() 可先抛出，finally 无条件 destroy。已改为**先解析 bind/验证接收者，再雕返回槽**（`VariantSlot.returnSlot` + proc 回来立刻 `markConstructed()`），并审计同类调用点（NodeAccess 六处、SignalArguments 两处、Marshalling 三处改 `raw` + 显式标记）。负例按评审要求跑出来了，不是"没崩"：`api_probe` 用例 M 五次测量调用——M2 错类 / M3 死 receiver `slots=0/0/0/0 ret=0/0`（未构造槽不析构），M1 正常 / M5 引擎拒绝（`CallError=4`）`slots=1/1/0/0 ret=1/0`（恰好析构一次），每次调用另断 `skipped/repeat/ret_unconstructed` 全 0；三份负例日志 `logs/qoder-parity/p0-1-slot-before.log`（改前重建：`failures=3` 而释放侧三格全 0、引擎一句话不说 ⇒ 只有 carve 计数抓得到）、`p0-1-slot-negative.log`（顺序错跟踪对：`failures=19`、`slot_return_unconstructed` 非 0、退出码 1）、`p0-1-slot-objlist-regression.log`（**本批自己踩到的红**：`released` 粘性使 `walkIndexed`/`readDictionary` 复用的槽第二次起释放不了任何东西 ⇒ `object_list_probe` `failures=5`、`slot_destroy_repeat=20`、`Gradient:3`、2 个 ObjectDB 泄漏；修法是 `markConstructed()` 重新武装槽，修后 `Gradient:2`、`released=2 left=0`、`ref_destroy=4` 与 HEAD 逐格相同）。`dev.py check` exit 0、56 场全绿（`p0-1-slot-check.log`）。产物侧（macOS/iOS/Android）未随本批重跑，与 #60 的成对重导出一起收。机制见 docs/M2_SCRIPT_LANGUAGE_ABI.md §5novemviginties、矩阵新增 6.12。
- [x] **导出资源直接赋值的写入时所有权 · 子项 A（标量与整体赋值）**（已闭合@2026-11-04，提交 `833a7c0`、构建 `6e01d184ef51b33f`；容器可变别名那一半当时留给 getter 的 `settle`，评审拒绝，见下面子项 B）：契约落在**赋值那一瞬**——先取新凭证→装字段→再还旧凭证，Kotlin 直写与引擎 `set` 走**同一份生成访问器**，派发出口对账降级为防线。实现是**构建期保行源码改写**（不用编译器插件，字段属于用户自己的类）：`script-tables.gradle.kts` 除引擎侧表外另出一份改写副本到 `binding/build/generated/godotScriptSources/`，`nativeMain` 指向副本，`deployScriptSources` 仍部署作者原字节，引擎表仍从原文解析；改写只**向声明所在最后一行追加**，任务内 `check(行数相同)` 把任何行号漂移变成构建失败——这是承重的，`dev.py:2066` 断 `atos` 输出里的 `(fault_probe.kt:{call_site})`、`dev.py:543` 断 `player\.kt:\d+:\d+`，都按 basename+行号取。可导出对象拼写是封闭集 `{Node, Node2D, RefCounted}`（`script-tables.gradle.kts:383`），据此 `holdsReferences() = writable && (type=="RefCounted" || containerElementType(type)=="RefCounted")` 是**完备谓词**：27 个脚本文件里只有 2 个、4 个属性会被改写（`chain_base.kt` 的 `badge`，`export_holder.kt` 的 `style`/`pack`/`styles`）。运行侧 `godot.binding.ExportedRefs`：`take`（每资源一条 `RefCountBridge.reference` + `OwnedRefs.registerIdentity`）、`install`（`PropertyRefs.swap` 换票据，**放锁之后**才 release，因为 `unreference` 可能释放资源并重入本语言）、容器另有 `settle` 挂在 getter 上。`siSet` 里原先私有的 take/rollback 已删（引擎通道两处拒绝都发生在赋值之前），`PropertyRefs.take/giveBack` 已删，只剩 `swap`/`align`/`reconcile`。四个新计数器 `prop_write_take`/`prop_write_release`/`prop_write_detached`/`prop_settle_changed` 已在字段、`counted()`、`probeState()` 三处登记。**评审点名的三条触发全部在同一个 Kotlin 方法内部观察到**（`EXPORT_OBSERVE` 行即存档证据）：①`style = fresh; fresh.release()` 之后字段里的 B 仍 `alive=true refs=1` 且跨两帧存活（`kotlin_write_swap_observed`，`kotlin_hold_style_direct` 由悬空负例**变正例**，g1 现断 `is_instance_id_valid(held_id)`、`_refs(holder)==1`、导出通道读回一致、`prop_write_take==1`、`prop_reconcile_take==0`）；②引擎 set 唯一持 A、方法内 `style = null` 后立刻查，A **当场** `alive=false`、`after=-1`、`field=0`（`kotlin_write_clear_observed`，不再等到 GDScript 调用返回）；③可变别名 `packAlias.add(x)` / `stylesAlias[k]=v` 在一次调用内生灭，getter 的 settle 当场收齐（w3-list/w3-map：`settled=1 added=2 died=false heldAlive=true held=1`）。另测：自重赋值 `style = style` 不掉零（`before=1 alive=true refs=1`）、嵌套派发在**本帧内**被连接的闭包清字段（w4 `died=false before=true after=false field=0`）、写后故意抛出经 `userBoundary` 展开票据仍在（w5，`boundary_sites=ExportHolder.kotlin_write_then_fail:1`）、`set_script(null)` 换装与宿主死亡两条路票据全部匹配且 `prop_write_detached=0`（w6-remount/w6-doomed）。`prop_get_dead==begin+1` 这条 j 组不变量**诚实保住**：`RefCounted` 导出已不可能产生死读，所以 g2 的悬空负例改成释放一个赋给 `target` 的 `Node2D`（节点无引用计数，什么都保不住它）。k 组判据改为 `prop_write_take/release` 且 `prop_reconcile_take==0 && prop_reconcile_drop==0`（"边界那一趟不得不去修写入时访问器已经做过的事"）；k5 反过来只认 `prop_reconcile_take/drop` 与 `prop_settle_changed==2`、`prop_write_take==0`（"别名改动没被当成一次赋值"）。三份负例：`logs/qoder-parity/p0-2-write-time-negative-setter.log`（N1 把生成的 setter 摘掉＝上一轮的出货形状：`failures=39`，**引擎侧 d1/d2/e5 也一起红** ⇒ 两条通道确实统一在一个访问器上）、`p0-2-write-time-negative-settle.log`（N2 摘掉容器 getter 的 settle：`failures=10`，只有 w3×8+k5×2，标量全绿 ⇒ 隔离成立；方法内 `added=1 died=true heldAlive=false` 对正例 `added=2 died=false heldAlive=true`，正是评审指的那个先释放后指名的窗口）、`p0-2-write-time-negative-order.log`（N3 改成先还旧再取新：`failures=13`，`w2-self before=1 alive=false refs=-1`、`prop_lease_fail=1` ⇒ 自重赋值在缝隙里把唯一引用掉到零，随后的 take 被 `core/object/ref_counted.cpp` 拒）。剥掉 N3 脚手架重建，摘要**逐字节回到当时的正例值 `4ae9c90f7a4daa8e`（此后为修正三处**注释里**的过期行号引用，摘要变为 `6e01d184ef51b33f`；两个摘要之间只有注释差异，`EXPORT_OBSERVE` 九行与全部账本格逐字节相同，56 场在两者下都 `CHECK_EXIT=0`）** ⇒ 脚手架没有留在货里。`dev.py check` exit 0、56 场全绿（`p0-2-write-time-check.log`），尾态 `prop_write_take=47 release=33 detached=0 settle_changed=8 prop_reconcile_take=4 drop=4 fail=0 skip=0 prop_lease_fail=0 prop_get_dead=1 owned_live=0 instances_alive=0`（`p0-2-write-time-after.log`）。机制见 docs/M2_SCRIPT_LANGUAGE_ABI.md §tricies、矩阵 6.13/3.3。产物侧（macOS/iOS/Android）未随本批重跑，与 #60/#65 一起收。
  - [x] **子项 B：容器可变别名的变更时所有权**（已闭合@2026-11-04，构建 `547260d8e79eea42`）：评审拒绝子项 A 的全面关闭，理由可观察——`ExportedRefs.settle` 只在**下一次属性 getter 读取**时取还元素票据，而原 w3 在 `alias.add/put` 之后**特意读了** `pack.size`/`styles.size` 才 `fresh.release()`，测试自己把票补上了；合法顺序 `alias.add(fresh); fresh.release(); 查 isAlive` 全程不读属性 ⇒ 资源在方法返回前死亡，getter 之后不能复活；`alias.remove` 后不读，旧元素票据滞留。**修法不是把粒度说得更细，而是换持有者**：Kotlin 层只有三条路——(a) 构建期改写工厂拼写让作者手里那个对象本身就是持有者；(b) 复制进绑定存储（评审禁止：静默复制破坏别名语义）；(c) 读时对齐（被拒的那条）。取 (a)。`coveredMutableFactories`（`script-tables.gradle.kts:543`）：`mutableListOf`/`arrayListOf` → `godot.binding.OwnedContainers.listOf`、`mutableMapOf`/`linkedMapOf`/`hashMapOf` → `…mapOf`；`factoryEdits`（`:604`）**同行替换**，零行号漂移由原有 `check(副本行数 == 原文行数)`（`:783`）一并守着；`refusedMutableFactories`（`:562`）九个未覆盖拼写是**构建失败**点名 `文件:行` + 补救，`raiseIfFailed()`（`:790`）在任何写入（`:791`）之前跑 ⇒ 一次拒绝留下**零份**生成源码。容器 setter 换成 `ExportedRefs.rebind`（`ExportedRefs.kt:82`）：claim 挂到即将指名的值、从 `previous` 摘下（`previous === value` 跳过 ⇒ `pack = pack` 无害）；新文件 `OwnedContainers.kt`（643 行）每个变更走 **take → mutate → give back**，被 backing 拒绝时先 `giveBack` 再重抛集合自己的异常；视图（`subList`/`iterator`/`listIterator`/`entries`/`keys`/`values`）共享父 claims ⇒ `iterator().remove()`、`subList().clear()`、`Map.Entry.setValue`、`keys.remove`、`values.remove`、`sort()`（stdlib 用 `listIterator().set()` 实现）同一条规则。**不复制、不换身份**（`pack === packAlias` 仍成立）；未挂载的容器纯委托零记账。六格新账本 `prop_container_take/release/attach/detach/wrap/unheld`。**评审点名的正例已补**：w7-list/w7-map 同一方法内 `alias.add/put → release 创建凭证 → alive=true`、**全程不读属性**、跨两帧存活并经导出通道读回同 id；`remove/clear → dead=true` 直接观察旧 id 立即失效；w3 重排为不插任何属性读取。别名面全覆盖 w8–w13 + 自重赋值 w12b/w10b（`before=1 alive=true refs=1`）。正例 `EXPORT_RESULT failures=0`、exit 0、18 条 `EXPORT_OBSERVE`；尾态 `prop_container_take=19 release=19`（恰好闭合）`attach=31 detach=21 wrap=16 unheld=0`，三条防线**一格未动**（`prop_settle_changed=0`、`prop_reconcile_take=0 drop=0 fail=0 skip=0`、`prop_lease_fail=0`、`prop_write_detached=0`），`owned` 账闭合（89=74+15）。`dev.py check` **56 场全绿 exit 0**。**六份负例**：N4 工厂改写关掉 `failures=51`；N5 工厂开着+钩子 no-op `failures=50` 而 `wrap==0` **保持绿**（两半隔离）；N6 摘 detach `failures=5` 全是 w13；N7 拒绝拼写 ⇒ **构建失败** `export_holder.kt:501`、零份生成源码；N8 顺序反过来 `failures=8` 恰好 w12b×4+w10b×4；N1 重测摘访问器 `failures=44`、`prop_container_attach=0 take=0`（**级联退化，只作旁证**）。**N2 重测（诚实上报）**：摘掉 getter 的 settle 现在 **exit 0、`failures=0`**（上一轮同脚手架 `failures=10`）⇒ 所有权已从读时搬到变更时；按评审「保留 getter/dispatch 对账作为防线可以」，两者留树但已不承重。剥掉 N8/N1 脚手架重建，摘要**逐字节回到 `547260d8e79eea42`**。矩阵 3.3/6.13 **未被扩大**，容器面另立 **6.14**；机制见 docs/M2_SCRIPT_LANGUAGE_ABI.md §5duotriginties；证据 `logs/qoder-parity/p0-2-container-{after,check,negative-factory,negative-hooks,negative-detach,negative-refusal,negative-order,negative-accessors,negative-settle}.log`。
  - [ ] **子项 C（限定，未闭合）**：**不是覆盖拼写**造出来的可变容器。`rebind` 对这种值走「在它自己的存储上包一层」分支（`prop_container_wrap`，本批 16 次），别名语义与身份都保留；但 Kotlin/Native 的 `is MutableList` 运行期答案不可靠，所以那一支是 `as? MutableList` **失败即原样装入** ⇒ 只有 getter 的 `settle` 与派发出口对账覆盖，没有变更时钩子。要闭合得给出一个不依赖运行期 `is` 的判定（生成期按**声明拼写**决定要不要强制包装、或让拒绝面覆盖到"能赋给容器导出的全部值来源"），并补对应负例。另一条已明写的静默路径：元素在 take 之前已死时被 `ContainerRefs.refCountedId`（`isRefCounted(死 id)==false`）**跳过且不计数**，抓住它的是 take/release 算术而不是某一格计数。

  <details><summary>派发边界缓解的已完成记录（`d36c058`、构建 `f0a382cca0ee13d7`；**不足以核销本项**，现为本项的防线）</summary>

  原状是 `PropertyRefs` 只由 `siSet` 调用，Kotlin 侧 `style = null` / `style = other` / `pack = listOf(...)` 是写进用户自己类的普通字段写，没有任何回调宣告它，租约只在 `siFree` 的 `OwnedRefs.releaseAll` 才归还——即宿主整个生命周期都持着一条字段已不再指名的引用。修法是**在每次进入用户代码的派发出口做一次租约对账**（`PropertyRefs.reconcile`），不是逐样例手写 setter：读回走**生成器已经产出的同一个 `read` 访问器**（`siGet` 用的那个），所以两条通道不可能对"属性持有什么"各说各话；`ScriptProperty.holdsReferences` 由**声明拼写**决定要不要读回（可导出对象拼写是封闭集 `{Node, Node2D, RefCounted}`，`script-tables.gradle.kts:383`），无资源导出的类整条跳过；对账是**按 id 的多重集匹配**而不是"全放全取"，字段仍指名的资源保留原票据、绝不经历一次无引用瞬间（`prop_reconcile_take==0` 是这条的判据）；容器按**出现次数**记账，`[B, B]` 取两条，与引擎通道 `take` 逐条一致。**两个用户代码入口都挂了**：`siCall`（含体抛出后仍对账）与 `CallableBridge.invokeHandler`（闭包不是 `siCall`）。**粒度写明**：一致性在派发结束时恢复，不是赋值那一瞬；跨调用留存的别名改动由下一次调用收回。验收：`export_probe` 新增 **k1–k6** 组，全程**宿主存活**，判据取资源**存活/死亡**（`is_instance_id_valid`）而非引用计数（GDScript 读计数会带上读它的那个 Variant）——k1 引擎 set 持 A→Kotlin 清 null→A 当场死、k2 A→Kotlin 换 B→A 当场死且调用方与参数包装都放掉后 B 跨帧仍活、再清 null 归还 B、k3 `List` 整体替换（含同资源两次 ⇒ take=2）、k4 `Map` 整体替换、k5 **可变别名**增删（字段始终指名同一个容器对象，元素在其下变动）、k6 闭包清字段＋"未改写的字段必须保住票据"；g 组两格随修复改变（`refs=1→2`、`owned_live +1→+2`，即属性现在为 Kotlin 侧写取了自己的一条引用，与引擎 set 同形）。三份负例：`logs/qoder-parity/p0-2-ownership-before.log`（两个钩子都关：`failures=31`，k1–k5 全红、`owned_live` 不归零；k6 未执行——k5 留下的死包装器使 `kotlin_pack_text` 在边界内抛出被拒，GDScript 中止函数，这本身是"缺租约会变成硬调用失败"的额外证据）、`p0-2-closure-negative.log`（只关闭包钩子：`failures=2`，**只有 k6 红** ⇒ 两个入口互相独立）、`p0-2-retake-negative.log`（把对账改成"全放全取"：`failures=7`，**存活断言全绿而票据保持断言全红** ⇒ 该变异不泄漏、只churn，证明那几格判据是承重的）。`dev.py check` exit 0、56 场全绿（`p0-2-check.log`），尾态 `prop_reconcile_take=8 drop=12 fail=0 skip=0`、`owned_open=42 = released 29 + dropped_on_free 13`、`owned_live=0`。**g 组记录的另一方向缺口原样保留、未宣称修好**：`kotlin_hold_style_direct`（Kotlin 侧创建后自己 `release()` 掉创建引用）仍留悬空包装器，对账时该 id 已死 ⇒ 不取租约，`prop_get_dead`/`boundary` 断言照旧。产物侧（macOS/iOS/Android）未随本批重跑，与 #60/#65 一起收。

  </details>
- [ ] 补export_probe的统一probe_result尾部，纳入iOS PROBES，执行同源全部断言、预期拒绝和清理；不可仅交叉编译。
- [ ] 覆盖率报告增加**每个方法/属性**的声明类、签名、生成/属性覆盖/跳过状态及理由。分别核对输入数=各分类总数；API_STATS数字相同不能证明生成内容相同，追加输入/生成清单摘要校验。
- [ ] 失败构建/错误API输入保留旧部署；负例修改必须恢复，源码/库/符号/注册表一致。**（#66，**下一条**：`dev.py:137-160` `staged_deploy` 今天先换 dylib 再删/拷 dSYM，任一步失败必须留下旧的一致部署，并补"缺 dSYM"与"拷贝失败"两条负例 + 恢复后逐格回原值 + 临时文件不留。）**

## P1：标准 Kotlin 源码与可扩展绑定地基（接续B5）

- [ ] 用Kotlin编译器语义或等价可靠分析替代逐行/花括号计数；覆盖lambda、嵌套作用域、字符串/注释、表达式体、跨行声明、import别名及多包同名类。语法解析通过不等于类型语义通过。
- [ ] 脚本继承、继承成员元数据/虚方法/arity、默认参数、vararg、可空参数/返回、计算属性与访问器；Kotlin内部重载合法，引擎暴露的同名重载需明确分派/名称策略，不能只按参数数目猜类型。
- [ ] 泛型业务代码正常编译；只对不可跨边界声明给出精确文件行号错误。普通辅助类/函数不应被当作注册脚本。多文件共享逻辑遵循Kotlin语义，不伪造Kotlin不存在的partial class。
- [ ] 标准注解与声明生成：Export/Signal/Tool/GlobalClass/Icon/Rpc；业务逻辑只来自实际编入库的用户代码，不回手写镜像表。
- [ ] 编译负例确保错误类型/歧义/不支持边界确实失败，且不会部署半生成产物；新增/删除/改名/重复类路径回归保留。

## P2：补全类型系统并批量扩 API

- [ ] 数学和Variant族：Vector2/2i/3/3i/4/4i、Rect2、Color、Quaternion、Basis、Transform2D/3D、Projection、Plane/AABB、RID、NodePath、Packed数组等，覆盖方法参数/返回、属性和信号；尺寸/精度按ABI验证。double构建拒绝分支真实执行，或实现正确支持。
- [ ] 正确的Resource/RefCounted返回所有权：返回Variant销毁前取得有效凭证；duplicate()/加载新资源后跨帧仍活，释放/换装归还。不可把“跳过资源返回”当最终完成。
- [ ] Variant、StringName/Callable/Signal值、枚举/bitfield、可空对象、嵌套与类型化容器；Callable容器/导出需对应借用留存/销毁规则。List/Map快照与变更语义写明并测，不冒充共享可变引擎容器。
- [ ] API生成扩到全部目标ClassDB面：继承、属性、方法、信号、虚方法、静态方法、单例、默认参数、枚举/常量；按输入逐成员报告差额，不用少数代表类声明全覆盖。
- [ ] 按真实游戏路径逐批验收：资源加载/文件→输入与2D/3D→动画→物理信号和查询→音频→UI。至少各一条完整创建/加载→调用→引擎读回→销毁/切场景链；生成数量不等于行为通过。
- [ ] bind尾参进入SignalArgs、deferred/one-shot/persist组合、信号Callable retainFor；非主线程引擎调用明确拒绝或安全投递，补并发取还与压力场景。

## P3：编辑器日常工作流

- [ ] GUI真实创建/挂载两个.kt，编辑标量/对象/资源/容器属性，撤销重做，保存关闭重开再运行；Connections面板选Kotlin方法连接并真实发射。截图和行为断言同时保留，打开编辑器不算验收。
- [ ] Tool脚本编辑器执行与关闭清理，GlobalClass类型选择器、自定义Resource、外部.tres/PackedScene/Script属性及revert/占位实例路径。
- [ ] 编辑器一键构建、错误显示并跳转.kt:line、外部IDE工程/补全入口；成功后自动安全重跑，失败保留旧产物。
- [ ] 编辑器保持打开的构建循环：先测新库路径/版本替换及对象清理。分开记录游戏重启、编辑器场景保留、运行实例迁移；安全换码需要旧函数指针/回调/StableRef/线程全部退出，不凭_reload存在判定。

## P4：尽早交付真实应用，持续回归

- [ ] macOS独立Debug/Release应用导出运行；iOS模拟器Debug/Release实际安装运行相关完整探针；Android SDK/模拟器+APK构建安装运行，不能以.so/.a编译代替。
- [ ] 不打包完整.kt源码仍能挂载场景：保留合法路径/类元数据和资源加载契约，测试导出后新增进程冷启动。
- [ ] 真正崩溃符号化、异常源文件行号、启动耗时/包体；Debug/Release产物与符号逐一对应。
- [ ] iOS真机缺设备/签名如实标阻塞；Windows/Linux目标列出构建与运行证据要求，在可用环境实现验收，禁止直接“不适用”。

## P5：调试、C#对照与最终交付

- [ ] 用户源码断点、单步、调用栈、参数/局部变量、对象字段查看、异常定位，接入Godot调试器或可复现IDE路径。K/N DWARF限制不能变成删除产品要求；可通过语言调试接口/生成的字段描述实现，注明实现成本。
- [ ] 安装同版本.NET Godot与.NET SDK，逐项跑矩阵C#参考工作流并记录限制；其安装不阻塞独立开发。C#现状与本项目产品要求分列。
- [ ] 独立小型示例游戏覆盖输入、运动、碰撞、动画、音频、UI、资源保存与切场景，桌面/移动实际运行；不把探针项目等同于教程式成品。
- [ ] 干净副本初始化→构建→运行→导出复现、CI与版本化本地发布包，依赖版本/安装步骤明确，二进制缓存不混进源码仓库。
- [ ] 逐格核销原矩阵所有要求；真实外部阻塞单列。保持未完成项，不能靠改状态、聚合计数、移出清单或堆文档宣布全面对等。

## 每轮结束的交接格式

提交/工作树；具体实现；新增正例与原缺陷负例；桌面/iOS/Release/GUI分别的命令、产物摘要、成功标记、退出状态及清理；未完成项与下一批。简短给出最终回复，使Codex能在整轮结束后统一评审；下一轮继续清单，不要求用户重复授权。
