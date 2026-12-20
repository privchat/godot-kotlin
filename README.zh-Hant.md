# Godot Kotlin

[English](README.md) · [简体中文](README.zh-Hans.md) · **繁體中文** · [日本語](README.ja.md) · [한국어](README.ko.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Tiếng Việt](README.vi.md)

用 **Kotlin/Native** 在 Godot 中開發 2D 與 3D 遊戲、場景腳本及編輯器工具。Godot Kotlin 遵循官方 GDExtension ABI 與 ScriptLanguage 介面規範，直接整合至 Godot 引擎。Gradle 會將腳本與繫結程式碼編譯成原生函式庫，匯出的遊戲不需要 JVM。

> **目前為 Apple Silicon Mac 整合預覽版。** 專案目標是 **100% 涵蓋官方 Godot C# 開發流程**。本專案獨立開發，部分功能仍有差異。詳見[功能對照表](docs/CSHARP_PARITY_MATRIX.md)與[待辦事項](TODO.md)。

[Godot 4.8-stable](tools.lock.json) · macOS arm64 · Kotlin/Native · GDExtension · [Apache-2.0](LICENSE)

## 快速入門

安裝 Xcode 命令列工具、Python 3 與 JDK 17 以上版本。將以下兩個官方壓縮檔下載到 `~/Downloads`，無須解壓縮。首次建置可能會下載 Gradle、Kotlin/Native 及 LLVM。

- [Godot_v4.8-stable_macos.arm64.zip](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_macos.arm64.zip)
- [Godot_v4.8-stable_export_templates.tpz](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_export_templates.tpz)

```sh
git clone https://github.com/privchat/godot-kotlin.git
cd godot-kotlin
python3 dev.py setup --from "$HOME/Downloads"
python3 dev.py build
python3 dev.py run
```

`setup` 會核對檔案大小與 SHA-256，`build` 將偵錯函式庫和腳本部署至 `test-project`，`run` 在無視窗模式下執行基本場景。執行 `python3 dev.py editor` 可開啟編輯器查看專案。

**試玩 [Kotlin Dodge](examples/kotlin-dodge/README.md)。** 下列指令會建置遊戲，從標題畫面自動遊玩至遊戲結束再返回，最後匯出並測試 macOS 應用程式。參閱[玩家輸入與碰撞處理](examples/kotlin-dodge/kotlin/dodge_player.kt)。

```sh
python3 demo.py build
python3 demo.py play
python3 demo.py export
```

## 將 Kotlin 加入自己的遊戲

### 1. 建立空白 Godot 專案並關閉編輯器。將 `GAME` 改為專案的絕對路徑，在同一個終端機工作階段中從儲存庫根目錄執行指令。請保留 `scripts/` 供部署使用。

```sh
GAME="$HOME/Games/MyGame"
test -f "$GAME/project.godot" && (
  set -e
  mkdir -p "$GAME/addons" "$GAME/kotlin"
  touch "$GAME/kotlin/.gdignore"
  rsync -a --exclude=bin/ test-project/addons/godot-kotlin/ "$GAME/addons/godot-kotlin/"
)
```

### 2. 將程式碼儲存為 `$GAME/kotlin/mover.kt`

```kotlin
package game

import godot.scripting.Export
import godot.scripting.Node2D
import godot.scripting.Vector2

class Mover : Node2D() {
    @Export var speed: Double = 100.0

    override fun _ready() {
        setProcess(true)
    }

    override fun _process(delta: Double) {
        position = Vector2(position.x + speed * delta, position.y)
    }
}
```

### 3. 建置並部署偵錯函式庫

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployDebugMacos
```

開啟自己的 Godot 專案，在「專案設定 → 外掛程式」中啟用 **Godot Kotlin**，將 `res://scripts/mover.kt` 掛載至 Node2D。加入帶有紋理的 Sprite2D 子節點，將父節點放在可視範圍內。執行場景後，精靈會以每秒 100 像素向右移動。在 Inspector 中修改 `speed` 即可調整速度。請編輯 `kotlin/` 下的原始碼，關閉遊戲與編輯器後重新建置並開啟專案。部署時可能覆寫 `scripts/` 下的檔案。

## 模組功能與 C# 對照

| 模組 | 目前可用的功能 | 差異與限制 |
| --- | --- | --- |
| [腳本](docs/M2_SCRIPT_LANGUAGE_ABI.md) | Node 與 Resource 腳本、生命週期回呼、繼承、訊號、RPC、GDScript 互相呼叫。 | 公開給 Godot 的多載必須能以引數數量區分。產生器會拒絕有歧義的宣告。 |
| [引擎 API](docs/API_SURFACE.md) | 具型別的類別、屬性、列舉、向量、變換、Variant、封裝陣列與支援的 List、Map 結構。 | 請逐項核對方法簽章與虛擬方法。深層巢狀容器仍有限制。 |
| [遊戲玩法](examples/kotlin-dodge/README.md) | 場景、Control、HUD、InputMap、2D/3D 物理查詢、導覽、圖塊地圖與多人連線。 | 原生拖放、游標停留與多視窗焦點仍待桌面驗證。 |
| [圖形與媒體](logs/development/stable-4.8-video-holds/README.md) | 攝影機、網格、著色器、動畫樹、骨架、音訊與影片播放。 | 部分畫面已通過離屏 Metal 測試。視窗最終顯示及部分裝置操作仍待驗證。 |
| [資源與存檔](parity/scene-transfer/README.md) | ResourceLoader、ResourceSaver、背景載入、在地化與 `user://` 儲存。 | 移轉 C# 存檔前請核對整數位元寬度、列舉對應、空值位置與預設值。 |
| [編輯器擴充](docs/KOTLIN_RESOURCE_PREVIEW.md) | Inspector 匯出屬性、復原與重做、工具、選單、匯入器、glTF 回呼與 CPU 預覽。 | 部分平台匯入器、Gizmo 與虛擬方法回呼仍待驗證。 |
| [原始碼分析](binding/compiler-tools/editor-completion/README.md) | Kotlin PSI 與 K2/FIR、程式碼補全、型別推斷、擴充成員查詢與 KLIB 原始碼導覽。 | 語意工具需啟用編譯器宿主。跳轉時修改檔案可能導致目標失效。 |
| [偵錯](docs/CSHARP_PARITY_MATRIX.md) | 原始碼中斷點、逐步執行、區域變數、Watch 運算式與效能分析。 | 行內函式逐步執行、工作執行緒求值、混合呼叫堆疊及 CodeLLDB 整合仍有缺口。 |
| [Git](docs/LINKED_PULL_RECOVERY.md) | 歷程、暫存、差異、衝突預覽及部分 Fetch、Pull 流程。 | 複雜目錄衝突與子模組復原仍有限制。 |
| [發行](docs/MACOS_SIGNOFF.md) | 原生 Debug 與 Release 建置、不含 Kotlin 原始碼的 PCK、獨立 macOS 應用程式。 | Developer ID 簽署、公證與遠端 CI 仍待驗證。其他平台不在目前支援範圍內。 |

## 匯出與驗證

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployReleaseMacos
```

為自己的遊戲部署兩種函式庫後，使用 macOS arm64 預設組匯出。載入失敗時，請檢查 `addons/godot-kotlin/bin/{debug,release}/` 內的函式庫及 `godot_kotlin.gdextension` 中的路徑。下列指令會測試及匯出儲存庫內的**測試專案**。

```sh
python3 dev.py check --headless
python3 dev.py verify-native-only
python3 dev.py verify-debugger-break
python3 dev.py build-release
python3 dev.py export-macos
python3 dev.py export-macos-release
```

若 Godot 4.8 首次無視窗匯入完成後在結束時當機，可依 [dev.py](dev.py) 的流程重試一次。若再次當機，請保留兩份記錄並先排查原因。

## 從 C# 移轉

引數數量相同的多載請使用不同名稱，Godot 可能只公開第一個 C# 簽章。省略引數時，可使用[移轉工具](examples/call-transfer/ExplicitArguments.cs)讀取支援的基本型別在編譯時的預設值。參閱[跨語言測試](parity/call-transfer/run.py)。

[架構規範](docs/SPEC.md) · [已驗證功能](docs/COMPLETED_CAPABILITIES.md) · [待辦事項](TODO.md) · [舊版詳細指南（簡體中文）](https://github.com/privchat/godot-kotlin/blob/ee6fd305556a36942e4a836622ab8e339bd0af01/README.md)

## 開源授權與聯絡方式

Copyright 2026 Shanghai Boyu Information Technology Co., Ltd.（上海博予信息技术有限公司）

[Apache License, Version 2.0](LICENSE) · [NOTICE](NOTICE)

聯絡人 · 邹佳庆 (zoujiaqing) · [zoujiaqing@gmail.com](mailto:zoujiaqing@gmail.com)
