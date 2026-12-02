# 光标和纹理层枚举域

官方 Godot 4.8-beta3 无头查询 Control.get_cursor_shape 和 TextureLayered.get_layered_type。基线通过原有位宽检查，仍从三个路径读出九个未定义枚举值：光标返回整数、纹理层返回整数、纹理层返回 Kotlin 枚举包装值。

光标返回值限定为 ARROW 至 HELP。域外值回到当前控件默认光标。纹理层的两种 Kotlin 返回形式都限定为 2D Array、Cubemap 或 Cubemap Array，域外值回到 2D Array。20 项 Kotlin 断言、恢复、实例释放和官方 C# 合法值对照全部通过。此处实测公开 getter，实际指针绘制另需图形环境。

[原始日志、退出码和摘要](manifest.json)
