# Godot Kotlin

[English](README.md) · [简体中文](README.zh-Hans.md) · [繁體中文](README.zh-Hant.md) · **日本語** · [한국어](README.ko.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Tiếng Việt](README.vi.md)

**Kotlin/Native** で Godot の 2D・3D ゲーム、シーンスクリプト、エディターツールを開発できます。Godot Kotlin は公式の GDExtension ABI と ScriptLanguage インターフェースを通じて Godot エンジンに統合されます。Gradle がスクリプトとバインディングをネイティブライブラリにコンパイルするため、エクスポートしたゲームに JVM は不要です。

> **Apple Silicon 搭載 Mac 向け統合プレビュー版です。** 公式 Godot C# の開発ワークフローに **100% 対応することが目標**です。独立した実装であり、一部に差異が残っています。[機能比較表](docs/CSHARP_PARITY_MATRIX.md)と[残作業](TODO.md)をご覧ください。

[Godot 4.8-stable](tools.lock.json) · macOS arm64 · Kotlin/Native · GDExtension · [Apache-2.0](LICENSE)

## クイックスタート

Xcode コマンドラインツール、Python 3、JDK 17 以上を用意します。以下の公式アーカイブを両方とも `~/Downloads` に保存し、展開せずにおきます。初回ビルドでは Gradle、Kotlin/Native、LLVM がダウンロードされる場合があります。

- [Godot_v4.8-stable_macos.arm64.zip](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_macos.arm64.zip)
- [Godot_v4.8-stable_export_templates.tpz](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_export_templates.tpz)

```sh
git clone https://github.com/privchat/godot-kotlin.git
cd godot-kotlin
python3 dev.py setup --from "$HOME/Downloads"
python3 dev.py build
python3 dev.py run
```

`setup` はファイルサイズと SHA-256 を検証します。`build` はデバッグ用ライブラリとスクリプトを `test-project` に配置し、`run` は基本シーンをヘッドレスで実行します。エディターで確認するには `python3 dev.py editor` を実行します。

**[Kotlin Dodge](examples/kotlin-dodge/README.md) を試す。** 以下のコマンドでゲームをビルドし、タイトルからゲームオーバーを経てタイトルに戻るまで自動プレイした後、macOS アプリをエクスポートしてテストします。[プレイヤー入力と衝突処理](examples/kotlin-dodge/kotlin/dodge_player.kt)も参照してください。

```sh
python3 demo.py build
python3 demo.py play
python3 demo.py export
```

## 自分のゲームに Kotlin を導入する

### 1. 空の Godot プロジェクトを作成してエディターを閉じます。`GAME` をプロジェクトの絶対パスに変更し、同じターミナルでリポジトリのルートから実行します。`scripts/` は配置先として空けておきます。

```sh
GAME="$HOME/Games/MyGame"
test -f "$GAME/project.godot" && (
  set -e
  mkdir -p "$GAME/addons" "$GAME/kotlin"
  touch "$GAME/kotlin/.gdignore"
  rsync -a --exclude=bin/ test-project/addons/godot-kotlin/ "$GAME/addons/godot-kotlin/"
)
```

### 2. 次のコードを `$GAME/kotlin/mover.kt` として保存する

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

### 3. デバッグ用ライブラリをビルドして配置する

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployDebugMacos
```

プロジェクトを開き、「プロジェクト設定 → プラグイン」で **Godot Kotlin** を有効にし、Node2D に `res://scripts/mover.kt` をアタッチします。テクスチャ付きの Sprite2D を子に追加し、親をビューポート内に配置します。シーンを実行するとスプライトが毎秒 100 ピクセル右に移動します。インスペクターの `speed` で速度を変更できます。`kotlin/` のソースを編集し、ゲームとエディターを閉じてから再ビルドして開き直します。`scripts/` は配置時に上書きされることがあります。

## モジュール別の機能と C# との比較

| モジュール | 利用できる機能 | 相違点と制限 |
| --- | --- | --- |
| [スクリプト](docs/M2_SCRIPT_LANGUAGE_ABI.md) | Node と Resource のスクリプト、ライフサイクルコールバック、継承、シグナル、RPC、GDScript との相互呼び出し。 | Godot に公開するオーバーロードは引数の数で区別します。曖昧な宣言は生成時に拒否されます。 |
| [エンジン API](docs/API_SURFACE.md) | 型付きクラス、プロパティ、列挙型、ベクトル、変換、Variant、パック配列、対応する List と Map。 | シグネチャと仮想メソッドは一覧で確認してください。深い入れ子には制限があります。 |
| [ゲームプレイ](examples/kotlin-dodge/README.md) | シーン、Control、HUD、InputMap、2D・3D 物理クエリ、ナビゲーション、タイルマップ、マルチプレイヤー。 | ネイティブ環境でのドラッグ＆ドロップ、ホバー、複数ウィンドウ間のフォーカスは検証中です。 |
| [描画とメディア](logs/development/stable-4.8-video-holds/README.md) | カメラ、メッシュ、シェーダー、アニメーションツリー、スケルトン、音声と動画の再生。 | 一部のフレームを Metal でオフスクリーン検証済みです。実際のウィンドウ表示と一部のデバイス処理は未検証です。 |
| [リソースとセーブ](parity/scene-transfer/README.md) | ResourceLoader、ResourceSaver、バックグラウンド読み込み、ローカライズ、`user://` への保存。 | C# のセーブデータを移行する前に整数のビット幅、列挙値の対応、空き要素、既定値を確認してください。 |
| [エディター拡張](docs/KOTLIN_RESOURCE_PREVIEW.md) | インスペクターへの公開、元に戻す・やり直し、ツール、メニュー、インポーター、glTF コールバック、CPU プレビュー。 | 一部のプラットフォーム用インポーター、ギズモ、仮想メソッドの検証が残っています。 |
| [コード解析](binding/compiler-tools/editor-completion/README.md) | Kotlin PSI と K2/FIR、補完、型推論、拡張メンバーの検索、KLIB ソースへの移動。 | 意味解析にはコンパイラーホストが必要です。移動中にファイルが変更されると対象が無効になる場合があります。 |
| [デバッグ](docs/CSHARP_PARITY_MATRIX.md) | ソースのブレークポイント、ステップ実行、ローカル変数、ウォッチ式、プロファイリング。 | インライン関数のステップ実行、ワーカースレッドの式評価、混在スタック、CodeLLDB 連携は一部対応です。 |
| [Git](docs/LINKED_PULL_RECOVERY.md) | 履歴、ステージング、差分、競合のプレビュー、一部の Fetch と Pull 操作。 | 複雑なディレクトリ競合やサブモジュールの復旧には制限があります。 |
| [配布](docs/MACOS_SIGNOFF.md) | ネイティブの Debug・Release ビルド、Kotlin ソースを含まない PCK、単体の macOS アプリ。 | Developer ID 署名、公証、リモート CI は未検証です。他のプラットフォームは現在のサポート対象外です。 |

## エクスポートと検証

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployReleaseMacos
```

自分のゲームでは両方のライブラリを配置してから macOS arm64 プリセットでエクスポートします。読み込めない場合は `addons/godot-kotlin/bin/{debug,release}/` のライブラリと `godot_kotlin.gdextension` のパスを確認してください。以下はリポジトリの**テストプロジェクト**を検証・エクスポートするコマンドです。

```sh
python3 dev.py check --headless
python3 dev.py verify-native-only
python3 dev.py verify-debugger-break
python3 dev.py build-release
python3 dev.py export-macos
python3 dev.py export-macos-release
```

Godot 4.8 の初回ヘッドレスインポートが完了した後、終了時にクラッシュする場合は [dev.py](dev.py) と同様に一度だけ再試行します。再発した場合は両方のログを保存し、原因を調べてください。

## C# からの移行

引数の数が同じオーバーロードには別々の名前を付けてください。Godot が最初の C# シグネチャしか公開しない場合があります。引数の省略には、対応する基本型のコンパイル済み既定値を読み取る[移行ヘルパー](examples/call-transfer/ExplicitArguments.cs)が使えます。[言語間テスト](parity/call-transfer/run.py)も参照してください。

[設計仕様](docs/SPEC.md) · [検証済みの機能](docs/COMPLETED_CAPABILITIES.md) · [残作業](TODO.md) · [旧版の詳細ガイド（中国語）](https://github.com/privchat/godot-kotlin/blob/ee6fd305556a36942e4a836622ab8e339bd0af01/README.md)

## ライセンスとお問い合わせ

Copyright 2026 Shanghai Boyu Information Technology Co., Ltd.（上海博予信息技术有限公司）

[Apache License, Version 2.0](LICENSE) · [NOTICE](NOTICE)

担当者 · 邹佳庆 (zoujiaqing) · [zoujiaqing@gmail.com](mailto:zoujiaqing@gmail.com)
