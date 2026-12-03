# 原生 VCS 工作流与无头复跑

`KotlinGitStatus` 在 macOS 编辑器提供 Git 状态、当前分支、分支和远端名称、最近提交以及暂存区、工作区和提交的文本差异。提交差异以第一父提交为基线，根提交以空树为基线。缓冲区差异把编辑器传入的未保存文本与索引中同路径的 UTF-8 文件比较，限制文本大小与计算量。编辑器工具脚本可调用公开的 `KotlinGitStatus.indexed_buffer_diff(path, text)`。路径接受 `res://` 或项目相对路径。返回的字典含 `ok` 和 `hunks`。成功时 `old_unterminated_line` 与 `new_unterminated_line` 标出索引和缓冲区中缺少末尾换行的行号，0 表示无此行。比较面板把 Git 换行标记放在对应的差异行之后。 追加或删除末尾行使未终止行移到内部或从内部移到末尾时，也会显示换行差异。相同文本返回 `ok = true` 和空列表，缺失、越界、二进制及超限输入返回 `ok = false` 和空列表。每份返回数据是快照。全量比较超过百万矩阵单元时裁去共同开头，末尾换行状态相同时也裁去共同结尾，再在预算内比较剩余窗口。实测 3000 行中间修改、末尾换行变化和大范围变动拒绝，保留原始行号与仓库状态。见 [大缓冲区验收](p5-293-vcs-large-buffer.json)。窗口仍超出矩阵预算时，最多搜索 128 次插入或删除，并限制行比较次数。分散的插入、删除和末尾换行变化保留原始坐标。见 [稀疏差异验收](p5-294-vcs-file-remotes.json)。

```gdscript
var vcs := KotlinGitStatus.new()
var diff := vcs.indexed_buffer_diff("res://script.gd", text_edit.text)
vcs.free()
```

调用方释放自己构造的对象。这个读取接口只访问当前编辑器项目的 Git 索引，不要求启用 VCS 自动加载或授予写权限。Godot 的内部 `_get_line_diff` 回调共用同一差异实现。

要从编辑器直接比较当前脚本，将 [可选插件](../../editor-addons/kotlin-buffer-diff) 复制到项目的 `addons/kotlin-buffer-diff`，然后在 Project Settings → Plugins 中启用。打开脚本后，选择 Project → Tools → Compare Script Buffer with Git Index，差异会显示在底部只读面板。比较使用当前 CodeEdit 文本，保留尚未保存的编辑及磁盘原件。插件可独立于 VCS 自动加载使用。无头复跑命令为 `python3 parity/editor_vcs_buffer_panel.py`。

同一个插件也提供 Project → Tools → Compare Local Git Branch。输入已有本地分支名称，底部只读面板会显示当前提交和目标提交之间的补丁。比较只读两个已提交的快照，保留暂存、磁盘修改、工作树和所有引用。编辑器脚本可调用 `KotlinGitStatus.compare_local_branch(branch)`，成功返回 `{ok, current, target, patch}`，树一致时补丁为空。无提交、缺失或不是本地分支名称、配置了外部过滤器以及超过 256,000 字节的比较均返回 `{ok = false}`。无需写入授权或网络连接。上面的无头复跑命令也覆盖分支比较和面板释放。

默认只读。授权本地写入时，通过编辑器进程的 `GODOT_KOTLIN_VCS_WRITABLE_ROOT` 环境变量提供一个 canonical 仓库根路径。项目设置无法授予该权限。选择编辑器里的对应操作后，适配器可暂存已跟踪文件、取消暂存、创建提交、创建本地分支和删除已合并的本地分支。可切换到工作树内容与当前分支相同的已有本地分支，且要求所有跟踪内容干净。操作前重新检查仓库形状、Git 过滤器、进行中的合并或变基以及索引冲突。单项索引或引用更新由 Git 持锁提交，锁冲突时不会覆盖已有锁。批量操作由 Godot 逐个文件调用，每个文件单独成功或拒绝。提交使用仓库已有身份并禁用签名和 Git 钩子。

丢弃工作区改动另需启动变量 `GODOT_KOTLIN_VCS_DISCARD_ROOT` 指向同一个规范仓库根，仅有写入授权不会重写工作区。除标为「新增」的行由面板自行删除外，面板的丢弃按钮一律调用适配器的 `_discard_file`，参数就是状态行给出的仓库相对路径。适配器把一次丢弃定义为「该路径的工作区内容恢复为索引版本」，因此只接受索引仍保存该路径 blob、且 porcelain 的工作区列为 M 或 D 的单行状态。未跟踪文件、intent-to-add 的空 blob、类型变化和索引删除都拒绝，拒绝时不改文件、不改索引。仓库尚无提交时没有 HEAD 基线可核对，同样拒绝。成功以该路径的工作区差异归零、索引条目与暂存半边不变、HEAD 和当前分支不变为凭。锁定的 4.8-beta3 引擎提交 `c51ff06e8` 的 `modules/` 已不含内置 `git` 模块，没有引擎内实现可逐行对照，上述语义按引擎面板调用方契约与「只开放能证明结果且能安全恢复的操作」的自有规则定义。无头复跑仍走 `python3 parity/editor_vcs.py`，用例标记为 `VCS_WORKTREE_DISCARD case=…`：无丢弃授权、错误根、只读、未跟踪、intent-to-add、类型变化、索引删除七种拒绝，以及修改恢复、删除恢复、只重写工作区半边三种成功。P5-339 本轮只落实现与用例代码，构建与无头实测待复跑，故本节尚未标注验收证据。

通过启动变量 `GODOT_KOTLIN_VCS_SHOW_UNTRACKED_ROOT` 指定相同规范仓库根后，原生面板也可预览 Git 单独列出的未跟踪普通文件。仅显示 256,000 字节以内的文件，文本差异要求有效 UTF-8。折叠目录、忽略文件和符号链接默认保持隐藏。已授予预览根时，可用 `GODOT_KOTLIN_VCS_SHOW_UNTRACKED_FILE` 指定折叠目录内一个仓库相对路径。该文件仍须通过规范路径、普通文件、大小及 Git 忽略规则检查。也可用 `GODOT_KOTLIN_VCS_SHOW_UNTRACKED_FILES` 按行指定仓库相对路径。两种选项合计最多 16 条记录，列表最长 32,768 个字符，重复路径仅显示一次。列表超限时忽略列表，单路径选项仍可用。列表只指定文件。也可用 `GODOT_KOTLIN_VCS_SHOW_UNTRACKED_DIR` 选一个规范仓库相对目录，默认查看其直接子文件。可用 `GODOT_KOTLIN_VCS_SHOW_UNTRACKED_DIR_DEPTH` 指定 1 至 4 层，所选目录中的文件为第一层。整次最多检查 128 项，和显式文件合计最多 16 个。目录超限或深度无效时仅忽略目录选择。忽略文件、符号链接、嵌套 Git 仓库、超限文件及指定深度之外的文件保持隐藏。见 [P5-281 嵌套预览](p5-281-vcs-file-remotes.json)。暂存仍需独立写入及未跟踪文件授权。见 [P5-277 目录预览](p5-277-vcs-file-remotes.json)。见 [P5-273 验收](p5-273-vcs-file-remotes.json)。原生面板将这些行显示为「已修改」，让丢弃调用经过适配器并拒绝。标为「新增」会导致 Godot 自行删除文件。Git intent-to-add 的未暂存条目也由面板显示为「已修改」，只读和可写模式都拒绝丢弃。已有 intent 记录的文件可按已跟踪文件的写入授权暂存和撤回。见 [P5-269 验收](p5-269-vcs-file-remotes.json)。

另设 `GODOT_KOTLIN_VCS_STAGE_UNTRACKED_ROOT` 为同一规范根，并启用本节的写入授权后，可通过原生面板暂存 Git 单独列出的合规未跟踪文件。操作先用独立索引计算单文件的 Git 内容和模式，再校验创建补丁并以 Git 的索引锁更新真实索引。实测遵循 `core.filemode`、CRLF 转换和 `-text`。配置了外部过滤器的仓库继续拒绝。撤回暂存保留文件。路径失效、授权不匹配或索引已锁时拒绝。无头探针覆盖了原生面板的暂存、撤回和丢弃按钮路径。见 [P5-267 验收](p5-267-vcs-file-remotes.json)。

远端配置另需启动环境变量 `GODOT_KOTLIN_VCS_FILE_REMOTE_ROOT` 指定一个 canonical 裸仓库路径，只允许为该路径添加 `file://` URL。裸仓库路径中的普通空格、百分号、井号和问号在配置 URL 中依次写成 `%20`、`%25`、`%23`、`%3F`。标准文件 URL 保留路径分隔斜杠和非保留 ASCII 字符，其余字节使用大写百分号编码，包括引号、括号及 UTF-8 字节。原有的字面路径与仅编码 UTF-8 的拼写也继续接受，前提是逐字精确对应授权路径。任意混合编码和编码斜杠不通过核验。授权环境变量仍使用规范文件路径。字面路径中的 `%20` 对应 URL 中的 `%2520`，接收钩子核验直接使用授权文件路径。配置删除要求 URL 精确匹配、无跟踪引用且没有分支引用该远端。两项操作只编辑当前仓库的本地配置。 Unicode 空格分隔符（例如 U+00A0 和 U+2003）只接受标准大写百分号编码。制表符和换行符分别只接受 `%09` 和 `%0A`。完整比较 Git 返回的裸仓库位置。Unicode 行分隔符 U+2028 和段落分隔符 U+2029 只接受 `%E2%80%A8` 和 `%E2%80%A9`。其他控制字符继续拒绝。见 [P5-276 Unicode 分隔符验收](p5-276-vcs-file-remotes.json)。见 [Unicode 空格验收](p5-268-vcs-file-remotes.json)、[制表符验收](p5-270-vcs-file-remotes.json)和[换行符验收](p5-271-vcs-file-remotes.json)。

同时授予上述两个路径后，Fetch 和 Push 可在当前分支与该裸仓库的同名分支间传输。Fetch 先下载明确的提交，再以比较交换更新单个跟踪引用。Push 只发送当前分支，不允许强推、URL 改写或带接收钩子的裸仓库。Pull 先执行 Fetch，仅在跟踪内容干净、提交能快进且新旧树相同时更新本地分支引用。若 Pull 因树不同而拒绝，本地分支、索引和工作树保持原样，已经取得的跟踪引用可以前进。

HTTPS 传输也要求工作仓库写授权，并通过启动变量 `GODOT_KOTLIN_VCS_HTTPS_REMOTE_URL` 授予一个与已配置远端完全相同的可信 Git 服务地址。直连 HTTPS 可显式授权带本机接口名的链路本地 IPv6 URL，例如 `https://[fe80::1%25lo0]:端口/repo.git`。区域标识须使用 `%25`，远端配置必须与授权 URL 完全一致。Git 仍验证源站 TLS 证书。该地址须直连。SSH 和 Git daemon 同样接受链路本地地址中的 `%25接口名`，继续要求完全匹配的启动授权。SSH 验证对应地址及端口的主机密钥和指定身份，Git daemon 只允许取回。编辑器拒绝项目 HTTP 设置、URL 改写、重定向和凭据弹窗。可用启动变量 `GODOT_KOTLIN_VCS_HTTPS_PROXY` 显式指定 CONNECT 代理。明文 HTTP 仅允许 `http://127.0.0.1:端口` 或 `http://[::1]:端口`。显式指定 `GODOT_KOTLIN_VCS_HTTPS_PROXY_AUTH_METHOD=digest` 及专用凭据助手时可用 Digest 鉴权。明文 HTTP 上的 Basic 和隐式方法继续拒绝。HTTPS 源站仍独立验证证书和凭据。见 [P5-280 代理验收](p5-280-vcs-advanced.json)。HTTPS 代理按其主机名或数字地址验证 TLS。代理也可使用链路本地 IPv6 和编码的 `%25接口名`，该代理形状允许匿名连接，或通过独立凭据助手使用 Basic 和 Digest 鉴权。可用 `GODOT_KOTLIN_VCS_HTTPS_PROXY_CA_FILE` 指定单独的代理 CA。SOCKS5 与 SOCKS5h 支持回环 TCP 代理，可匿名连接或通过独立凭据助手做 SOCKS 用户名与密码鉴权。可显式指定 `socks5://127.0.0.1:端口` 或 `socks5://[::1]:端口`，由客户端解析源站。若用相同地址的 `socks5h://`，则由代理解析授权源站名称。两种方式都验证源站 TLS 证书。 两种协议也可显式授权带 `%25接口名` 的链路本地 IPv6 代理，例如 `socks5h://[fe80::1%25lo0]:端口`。这一路径允许匿名代理。使用 macOS 回环接口 `lo0` 时也可通过专用助手提供 SOCKS 用户名和密码。其他接口继续拒绝代理凭据。见 [P5-275 鉴权验收](p5-275-vcs-advanced.json)。也可显式指定 `socks5://localhost/绝对路径` 或 `socks5h://localhost/绝对路径` 指向本机 Unix 套接字。套接字必须位于规范路径，由当前用户拥有，直接父目录也必须归当前用户所有且仅允许该用户访问。更高层可写目录须由 root 或当前用户拥有并设有 sticky 位。代理地址拒绝嵌入凭据。HTTPS 代理、回环 TCP SOCKS 代理和私有 SOCKS 套接字代理可同时通过 `GODOT_KOTLIN_VCS_HTTPS_PROXY_USER` 与 `GODOT_KOTLIN_VCS_HTTPS_PROXY_HELPER` 指定用户名和专用的规范绝对凭据助手路径。HTTPS 代理默认使用 Basic，可通过 `GODOT_KOTLIN_VCS_HTTPS_PROXY_AUTH_METHOD=digest` 明确选择 Digest。回环 TCP（含 `%25lo0`）和私有套接字上的 SOCKS 代理使用 SOCKS 用户名和密码协商，应省略该 HTTP 鉴权设置。代理与源站凭据助手分别限定到各自的协议、地址与代理用户名。源站仍须通过 TLS 验证，HTTPS 代理另外验证自身的证书。私有服务可用 `GODOT_KOTLIN_VCS_HTTPS_HELPER` 指定可信、非交互、可执行的绝对凭据助手路径。使用自有 CA 时可另外指定 `GODOT_KOTLIN_VCS_HTTPS_CA_FILE`，证书和主机名验证仍生效。原生 VCS 面板的 Pull 仍限定为同树快进。

异树切换通过编辑器脚本调用 `KotlinGitStatus.checkout_worktree_branch(branch)`。启动时同时设置 `GODOT_KOTLIN_VCS_WRITABLE_ROOT` 与 `GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT` 为同一个规范仓库根。调用仅接受已存在的本地分支，检查已跟踪内容、未保存标签页、运行场景、Git 锁和目标文件类型，再使用 Git 的非强制切换及文件扫描。已有未跟踪或忽略文件的冲突会拒绝。固定 Godot 的原生分支菜单即使切换失败也会重载场景，因此异树切换使用此独立入口。调用方释放自己构造的适配器。

不同树的快进 Pull 可从编辑器脚本调用 `KotlinGitStatus.pull_worktree_branch(remote)`，使用相同的两项仓库根授权。适配器先读取当前分支的同名远端分支，再以固定提交执行 Git 的 `--ff-only` 更新。脏文件、分支分叉、忽略或未跟踪的冲突文件及已有锁会被拒绝。跟踪引用可能在取回成功后前进，工作树及当前分支只在快进成功时更新。API 返回布尔值，调用方负责释放适配器。

分叉合并通过 `KotlinGitStatus.merge_worktree_branch(remote)` 调用。除仓库写入、异树切换及远端授权外，启动时还需将 `GODOT_KOTLIN_VCS_MERGE_WORKTREE_ROOT` 设为同一个规范仓库根，并在仓库本地配置提交者身份。适配器要求当前分支和同名远端分支双方各自前进，并具有一至一百二十八个合并基。启动时可将 `GODOT_KOTLIN_VCS_WIDE_MERGE_BASES_ROOT` 设为同一规范仓库根，把合并及冲突预览、应用的合并基上限提高到二百五十六。也可将 `GODOT_KOTLIN_VCS_DEEP_MERGE_BASES_ROOT` 设为同一规范仓库根，提高到五百一十二。三个档位都要求这些提交至多对应六十四棵不同的祖先树，任一超限都会拒绝。见 [P5-274 验收](p5-274-vcs.json)。交叉历史由 Git 计算虚拟祖先，适配器解析每个实际合并基的树，并从每棵不同的树核对两端变化。启用稀疏检出、改变子模块引用或改变符号链接的合并会被拒绝。Git 先用内置驱动计算合并树；文本冲突不会进入索引，也不会创建待完成的合并。无冲突时生成有两个父节点的提交，再通过 Git 非强制更新工作树并扫描资源。远端跟踪引用在取回成功后可先前进。快进仍走独立的 Pull 入口。调用方释放自己构造的适配器。

有冲突时，使用同样授权调用 `KotlinGitStatus.resolve_worktree_merge(remote, {})` 预览。成功响应含 `ok`、`local`、`incoming` 和 `conflicts`，每个冲突含路径、两端 blob ID 和 `can_edit`。空 blob ID 表示该端删除文件。冲突路径支持除 NUL、LF、CR 之外的 ASCII 控制字符和 C1（U+0080–U+009F）。API 保留原始路径作为选择键，审查面板将制表符显示为 `\t`，其余控制字符用大写 Unicode 转义显示。LF 和 CR 路径仍拒绝。锁定的官方引擎扫描含换行的文件名时会触发文件系统缓存错误，见 [扫描对照](p5-278-vcs-newline-scanner.log)。见 [P5-278 制表符验收](p5-278-vcs.json)、[P5-289 C1 冲突路径和面板验收](p5-289-vcs.json)及 [P5-290 ASCII 控制字符与换行拒绝](p5-290-vcs-conflict-paths.json)。随后用同一远端和提交对提交完整的选择。下面的例子保留一个本地文件，并用手工解决后的 UTF-8 文本替换另一个文件。

```gdscript
var preview := adapter.resolve_worktree_merge("origin", {})
if preview.get("ok", false):
    var outcome := adapter.resolve_worktree_merge("origin", {
        "local": preview.local,
        "incoming": preview.incoming,
        "choices": {"one.txt": "ours", "two.txt": {"text": "Resolved text\n"}},
    })
    print(outcome.get("applied", false))
```

逐文件选择 `"ours"` 或 `"theirs"`，也可在两端均为相同权限的普通文件时提交 `{"text": "…"}`。选择删除的一侧会删去该文件。Git 报告的二进制冲突只接受一端的原始文件。审查面板可手工编辑统一 CRLF 的预览，提交时恢复 CRLF 并按实际写入的字节计算限额。混合换行或裸回车的预览只提供整侧选择。见 [P5-279 面板验收](p5-279-vcs.json)。最多处理 64 个冲突，每份手工文本至多 256,000 字节，合计至多 2 MiB。预览和应用都会重新验证普通文件及提交身份，应用时两端必须仍与预览一致，且冲突路径必须全部给出。冲突内容先写入临时索引，成功后才更新工作区。工作区、实际索引和当前分支在拒绝时保持原样，已取回的对象及远端跟踪引用可保留。预览也支持可核对的结构冲突。双方分别重命名同一文件时，可以选择一个目标名称。一端重命名、另一端删除时，可以选择保留新路径或删除。目录重命名时，另一端新增的文件可以保留原位置或移到建议位置。普通文件与普通文件目录冲突时，可以选择该文件或该目录树。预览给出 \`structure\`、\`ours_paths\` 和 \`theirs_paths\`，结构冲突只接受布局选择，单个结构组最多核对 128 项，整份计划最多处理 256 个结构文件路径。如果文件与目录冲突和子路径的重命名或修改／删除冲突重叠，且每个冲突都与两端提交中的同一份布局一致，预览会合并成一行，只能整组选择一端。预览保留独立冲突各自的选择。如果 Git 在文件与目录冲突中临时移开被修改的文件，并对同一索引条目另报修改／删除，预览只使用原路径显示一组文件与目录布局。两端布局与索引记录必须吻合。被移开的路径与重命名／删除或嵌套的重命名／重命名重叠时，原始文件在所有实际合并基中的内容对象和权限都必须与 Git 的第一阶段记录一致，两端布局也须逐项核对，才会合为一行。行键是文件与目录冲突的原路径。其他共享索引条目或无法映射到两端布局的形状仍会被拒绝。Godot 原生面板的 Pull 规则保持原样。

SSH 需要精确的 `GODOT_KOTLIN_VCS_SSH_REMOTE_URL`（`ssh://user@host/path`），以及 `GODOT_KOTLIN_VCS_SSH_KNOWN_HOSTS` 和 `GODOT_KOTLIN_VCS_SSH_IDENTITY` 两个规范绝对文件路径。客户端只用指定身份和主机密钥表，关闭交互、代理、SSH agent 和转发。无认证的 `git://` 需要精确的 `GODOT_KOTLIN_VCS_GIT_REMOTE_URL`，可用于 Fetch 和 Pull。该协议没有服务端身份验证，适配器拒绝向其推送。 HTTPS、SSH 和 Git daemon 均支持带方括号的 IPv6 数字地址，例如 `git://[::1]:9418/repo.git`。HTTPS 仍核对证书，SSH 仍核对主机密钥和指定身份。授权仍要求配置与启动变量逐字一致，换成同一地址的另一种写法也需要对应授权。

无授权丢弃工作区内容、改写提交、未授权的协议、重定向、强制传输继续拒绝。分支更新以可信且稳定的本地仓库为前提，Git 工作树操作不能对设备写入故障提供跨文件事务保证。

文件远端路径中的纵向制表符和换页符须使用精确的大写 `%0B`、`%0C` URL 编码，并由启动变量明确授权实际规范绝对路径。P5-286 在一次性裸仓库实测 Push、Fetch 和同树 Pull，拒绝原始控制字符、小写转义、重复编码、编码分隔符、错误授权及活动钩子。见 [控制字符路径验收](p5-286-vcs-file-remotes.json)。

P5-287 将同一规则覆盖到全部非 NUL ASCII 控制字符。无头实测一次性裸仓库的路径包含除已有独立探针覆盖的横向制表符和换行符以外的其余 ASCII 控制字符，包括回车和 DEL。大写规范 URL 通过 Push、Fetch 和同树 Pull，原始字符、小写、重复编码、编码 NUL 与分隔符等拒绝用例通过。见 [25 个路径用例](p5-287-vcs-file-remotes.json)。

P5-288 覆盖 UTF-8 编码的全部 C1 控制字符（U+0080–U+009F）。一次性裸仓库的大写规范 URL 通过 Push、Fetch 和同树 Pull。十八个用例还验证原始 C1 字符、小写 UTF-8 转义、重复编码、非法 UTF-8、编码 NUL 与分隔符、错误授权及活动钩子均被拒绝。既有 ASCII 控制字符用例继续通过。见 [C1 路径验收](p5-288-vcs-file-remotes.json)和[独立实跑](p5-288-vcs-controls-green.log)。

统一测试阶段使用已构建的 debug 扩展执行以下命令。探针只使用无头编辑器及一次性 Git 仓库，传输使用本机路径或回环服务。

```sh
python3 parity/editor_vcs.py --evidence logs/development/vcs-buffer-diff.json
python3 parity/editor_vcs_protocols.py --evidence logs/development/editor-vcs-protocols.json
```

提交历史面板使用 Git 首父差异及 50% 相似度识别重命名和复制。复制检测也纳入未修改的来源文件。Git 穷举阶段使用 `-l256` 阈值，超出阈值时仍可显示 Git 返回的添加和删除。适配器保留旧路径和新路径，面板按 Godot 的布局显示新路径及实际改动行。P5-282 探针点击历史项，核对纯重命名只显示新路径、带内容变化的重命名只显示实际变化的区块，并验证索引及状态保持原样。见 [重命名面板记录](p5-282-vcs-file-remotes.json)。P5-283 通过同一入口核对二进制修改、可执行位变更和空文件新增，仅显示路径并保留真实文本变更的区块数。固定前缀下两侧路径必须一致，防止带空格、引号或转义的名称串位。见 [无文本区块记录](p5-283-vcs-file-remotes.json)。P5-284 从原生历史面板选择实际删除提交，验证二进制、空文件和文本文件删除均以原路径显示，文本删除行区块保留。见 [删除路径记录](p5-284-vcs-file-remotes.json)。P5-285 选择真实复制提交，核对纯复制只显示目标路径、带编辑的复制只显示实际修改区块。来源文件、索引及工作区保持原样。见 [复制差异记录](p5-285-vcs-file-remotes.json)。

P5-291 历史面板实测 Git 子模块指针新增、更新和删除。历史查询固定使用短格式，显示对应的提交对象 ID，并保留删除路径标题。探针以未检出的指针和相反的仓库 diff 配置运行，核对分支、暂存区、工作区和子模块目录。见 [历史面板验收](p5-291-vcs-gitlinks.json)。

P5-292 历史面板实测同一提交中分别新增、删除末尾换行的两个文件。Git 的缺少末尾换行标记显示在对应增删行内，行号和区块计数仍对应 Git 文本。见 [历史面板验收](p5-292-vcs-eof.json)。

P5-339 续：历史面板补 Git 配对预算两侧的提交形状。适配器按 `--find-renames=50% --find-copies=50% --find-copies-harder -l256` 查询单个提交，Git 只在候选数与相似度都够时把删除和新增合成一条重命名或复制。实测三档：三对内容毫无关系的改名给出 6 条目、0 重命名、3 新增、3 删除；16 对每份只差一行的改名给出 16 条目、16 重命名；300 对同样的改名让 Git 跳过穷举配对并在 stderr 建议把 `diff.renameLimit` 提到 331 以上，适配器收到 600 条目、0 重命名、300 新增、300 删除。低于五成相似度的配对永远不会合成一条，所以旧路径与新路径各自完整显示。六百条目会在差异标签里写一万两千克文本，因此适配器另开 `commit_history_diff(commit_id)`，返回虚拟方法同一份 `files` 行加 `ok` 标记，面板与探针共用同一条查询构造函数；空串、非对象名、四十个 `0` 与工作区相对路径四种输入都答 `ok=true` 且零条目。无头探针从原生提交列表按提交标题取对象 ID，核对三档的条目、配对、新增、删除、区块与行数计数，再点击低于相似度阈值的一行，核对面板显示六个真实路径、不出现 `File: /dev/null`、增删两半的正文都在且不含另一提交的路径。`parity/editor_vcs.py` 用与适配器逐字相同的 Git 参数复核同样三档计数。夹具在 `prepare(..., rename_budget_history=True)`，共十个提交，正好是面板列表的条数，故不与 `gitlink_history` 同时启用。本轮只落实现与用例代码，构建与无头实测待复跑，故本节尚未标注验收证据。

探针检查真实提交列表和差异面板、活跃 VCS 对象的 GDExtension 重载及状态恢复、明确授权后的暂存、提交、同树分支切换和文件远端配置、无授权时的拒绝、已有索引锁的保留，以及上一轮的仓库边界和游戏模式隔离。缓冲区探针通过类型化调用和动态调用读取同一份未保存的 `TextEdit` 文本，核对返回结构、相同文本、拒绝路径以及磁盘和索引保持原样。脚本通过后才生成本轮证据文件。

HTTPS 和异树切换的独立复跑命令为 `python3 parity/editor_vcs_advanced.py --evidence /tmp/vcs-advanced.json`。探针使用一次性 TLS Git 服务、凭据和仓库。

SSH、Git daemon 和异树 Pull 的回环验收入口为 `python3 parity/editor_vcs_protocols.py --evidence /tmp/vcs-protocols.json`。
