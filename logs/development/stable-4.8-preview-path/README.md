# 4.8-stable 磁盘资源预览和原生渐变

本批在 Apple M3 Max 上使用 Godot `6b1d9928d`、主仓库 `4d5fa8ef1` 和可选 `--editor-preview` 组合。未替换用户安装的编辑器。官方普通版和 .NET 版保留签名检查与无头注册对照，GPU 结果只适用于本组合。

## 故障与修复

1. 旧版已对内存资源按注册版本失效，按路径请求的 .tres 仍可取到上一个生成器的图像或空结果。四窗复现。首次 Mobile 进程只回调一次，后续 Forward+ 进程发现已有索引，甚至没有调用生成器。两者都没有按重新注册后的请求生成图像。
2. 脚本入口与 Kotlin 主线程代理现在登记为会话生成器。变更时使脚本图像和空结果失效，已领取请求不得回填过期缓存。脚本磁盘索引保留元数据，版本标记为不可跨会话复用。旧格式无法判明来源，版本 1 的索引会按需重建一次。成功的内置预览使用版本 2，脚本启停时仍保持内存命中。FileSystem 悬停恰好遇到缓存缺失时返回空字典。
3. 中间版 C# Mobile 的内置渐变预览出现过一次 `Invalid image: null`。原路径设置 GradientTexture1D 后立即读回，临时纹理同时安排延迟更新。新路径按相同宽度和颜色转换直接采样生成 RGBA8 图像，移除这段临时纹理读回。日志能证明空图，无法唯一确定当时的线程交错。

## 实测结果

四个后台窗口各交付 61 次，退出 0，双语 26 对图像一致。原路径缓存基线已有的 40 张图像未变。渐变改动前的批量复跑没有再次出现偶发空图。改动后冷生成 128 份渐变并逐像素核对，首图与对应旧版成功样本相同。内置网格、预览热缓存和 FileSystem 提示框均通过。最终通过的六个窗口均未激活，前台应用和指针位置未变。

## 复验

按[双语编辑器构建说明](../stable-4.8-preview-pair/README.md#复验)生成补丁，普通和 Mono 编辑器均使用相同组合。与实编源码差异逐字节核对，锁定源码通过 git apply --check --whitespace=error-all。同项目依次启动 Mobile 和 Forward+，使用不同进程验证已有索引。新建 32 个不同文件强制冷生成，检查每个主图的所有像素和小图存在性，保存首个斜坡样本。桌面变化的尝试单独保留，发生子进程报错时不自动重试。

```sh
python3 -B parity/editor_preview_pair.py "$ORDINARY" "$MONO" "$MONO_APP" "$TMP/results"
python3 -B parity/macos_passive.py --engine "$ORDINARY" --case preview --case tooltip --logs "$TMP/windows"
```

[结果和摘要](result.json) · [编译记录、实际引擎差异、失败、复验和读回图](evidence.zip)

归档内 baseline 为路径缓存修复前，after 为出现空图的中间版，checked/after 为元数据空值处理后，gradient/pre-gradient 和 gradient/after 分别为同一批量请求在渐变改动前后的结果。gradient/windows 为最终 FileSystem 和内置预览验收。未在此批重新导出、重跑全套无头 CI 或验证实体鼠标。强制等待退出探针仍要求专用引擎标记。

## 发布条件

本机有效签名身份为 0，godot-kotlin 公证配置查询退出 69，GitHub CLI 认证检查退出 1。正式分发需 Developer ID Application 和有效公证配置，远端 Apple Silicon 构建须取得 Actions 读取授权并核验运行记录。
