# Godot Kotlin

[English](README.md) · [简体中文](README.zh-Hans.md) · [繁體中文](README.zh-Hant.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · **Tiếng Việt**

Phát triển trò chơi 2D và 3D, viết mã cho cảnh và tạo công cụ cho trình biên tập Godot bằng **Kotlin/Native**. Godot Kotlin tích hợp với động cơ Godot thông qua ABI GDExtension và giao diện ScriptLanguage chính thức. Gradle biên dịch mã trò chơi và lớp liên kết thành thư viện gốc. Trò chơi sau khi xuất không cần JVM.

> **Bản xem trước tích hợp cho máy Mac dùng Apple Silicon.** Dự án độc lập này hướng tới **hỗ trợ 100% quy trình phát triển của Godot C# chính thức**. Một số chức năng vẫn còn khác biệt. Xem [bảng đối chiếu](docs/CSHARP_PARITY_MATRIX.md) và [công việc còn lại](TODO.md).

[Godot 4.8-stable](tools.lock.json) · macOS arm64 · Kotlin/Native · GDExtension · [Apache-2.0](LICENSE)

## Bắt đầu nhanh

Cài Xcode Command Line Tools, Python 3 và JDK 17 trở lên. Tải cả hai tệp chính thức dưới đây vào `~/Downloads` và giữ nguyên tệp nén. Lần biên dịch đầu tiên có thể tải thêm Gradle, Kotlin/Native và LLVM.

- [Godot_v4.8-stable_macos.arm64.zip](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_macos.arm64.zip)
- [Godot_v4.8-stable_export_templates.tpz](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_export_templates.tpz)

```sh
git clone https://github.com/privchat/godot-kotlin.git
cd godot-kotlin
python3 dev.py setup --from "$HOME/Downloads"
python3 dev.py build
python3 dev.py run
```

`setup` kiểm tra kích thước và mã SHA-256 của tệp. `build` triển khai thư viện gỡ lỗi và mã nguồn vào `test-project`. `run` chạy cảnh cơ bản mà không mở cửa sổ. Dùng `python3 dev.py editor` để mở dự án trong trình biên tập.

**Thử [Kotlin Dodge](examples/kotlin-dodge/README.md).** Các lệnh sau biên dịch trò chơi, tự động chơi từ màn hình tiêu đề đến khi kết thúc rồi quay lại, sau đó xuất và kiểm thử ứng dụng macOS. Xem [mã xử lý điều khiển và va chạm](examples/kotlin-dodge/kotlin/dodge_player.kt).

```sh
python3 demo.py build
python3 demo.py play
python3 demo.py export
```

## Thêm Kotlin vào trò chơi của bạn

### 1. Tạo dự án Godot trống rồi đóng trình biên tập. Đặt `GAME` thành đường dẫn tuyệt đối của dự án. Chạy các lệnh trong cùng một phiên dòng lệnh tại thư mục gốc của kho mã. Dành riêng `scripts/` cho việc triển khai.

```sh
GAME="$HOME/Games/MyGame"
test -f "$GAME/project.godot" && (
  set -e
  mkdir -p "$GAME/addons" "$GAME/kotlin"
  touch "$GAME/kotlin/.gdignore"
  rsync -a --exclude=bin/ test-project/addons/godot-kotlin/ "$GAME/addons/godot-kotlin/"
)
```

### 2. Lưu mã sau vào `$GAME/kotlin/mover.kt`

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

### 3. Biên dịch và triển khai thư viện gỡ lỗi

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployDebugMacos
```

Mở dự án, bật **Godot Kotlin** trong Project Settings → Plugins và gắn `res://scripts/mover.kt` vào một Node2D. Thêm Sprite2D có kết cấu làm nút con và đặt nút cha trong vùng hiển thị. Khi chạy cảnh, hình sẽ di chuyển sang phải 100 điểm ảnh mỗi giây. Thay đổi `speed` trong Inspector để điều chỉnh tốc độ. Sửa mã trong `kotlin/`, đóng trò chơi và trình biên tập, biên dịch lại rồi mở dự án. Quá trình triển khai có thể ghi đè các tệp trong `scripts/`.

## Tính năng và so sánh với C#

| Mô-đun | Tính năng hiện có | Khác biệt và giới hạn |
| --- | --- | --- |
| [Mã kịch bản](docs/M2_SCRIPT_LANGUAGE_ABI.md) | Mã cho Node và Resource, hàm gọi lại theo vòng đời, kế thừa, tín hiệu, RPC và gọi qua lại với GDScript. | Godot cần phân biệt các hàm cùng tên bằng số lượng đối số. Trình tạo mã từ chối khai báo mơ hồ. |
| [API của động cơ](docs/API_SURFACE.md) | Lớp, thuộc tính, kiểu liệt kê, vectơ, phép biến đổi, Variant, mảng đóng gói và các cấu trúc List, Map được hỗ trợ. | Kiểm tra chữ ký và phương thức ảo cụ thể. Các cấu trúc lồng nhiều cấp vẫn có giới hạn. |
| [Lối chơi](examples/kotlin-dodge/README.md) | Cảnh, Control, HUD, InputMap, truy vấn vật lý 2D/3D, tìm đường, bản đồ ô và chơi nhiều người. | Kéo thả, rê chuột và chuyển tiêu điểm giữa các cửa sổ gốc vẫn cần kiểm thử trên máy tính. |
| [Đồ họa và đa phương tiện](logs/development/stable-4.8-video-holds/README.md) | Camera, lưới, shader, cây hoạt ảnh, khung xương, phát âm thanh và video. | Một số khung hình đã được kiểm tra bằng Metal ngoài màn hình. Hình ảnh thực tế trong cửa sổ và một số thao tác thiết bị vẫn cần xác minh. |
| [Tài nguyên và lưu trò chơi](parity/scene-transfer/README.md) | ResourceLoader, ResourceSaver, tải nền, bản địa hóa và lưu trữ trong `user://`. | Trước khi chuyển dữ liệu từ C#, hãy kiểm tra độ rộng số nguyên, ánh xạ kiểu liệt kê, phần tử trống và giá trị mặc định. |
| [Mở rộng trình biên tập](docs/KOTLIN_RESOURCE_PREVIEW.md) | Thuộc tính trong Inspector, hoàn tác và làm lại, công cụ, trình đơn, trình nhập, hàm gọi lại glTF và xem trước bằng CPU. | Một số trình nhập theo nền tảng, gizmo và phương thức ảo vẫn cần kiểm tra. |
| [Phân tích mã](binding/compiler-tools/editor-completion/README.md) | Kotlin PSI và K2/FIR, hoàn thành mã, suy luận kiểu, tra cứu thành viên mở rộng và điều hướng đến mã nguồn KLIB. | Cần bật tiến trình chủ của trình biên dịch để phân tích ngữ nghĩa. Việc sửa tệp trong lúc điều hướng có thể làm vị trí đích mất hiệu lực. |
| [Gỡ lỗi](docs/CSHARP_PARITY_MATRIX.md) | Điểm dừng trong mã nguồn, chạy từng bước, biến cục bộ, biểu thức theo dõi và phân tích hiệu năng. | Chạy từng bước trong hàm inline, đánh giá trên luồng nền, ngăn xếp hỗn hợp và tích hợp CodeLLDB mới được hỗ trợ một phần. |
| [Git](docs/LINKED_PULL_RECOVERY.md) | Lịch sử, đưa thay đổi vào vùng chờ, so sánh, xem trước xung đột và một số quy trình Fetch, Pull. | Còn giới hạn với xung đột thư mục phức tạp và khôi phục mô-đun con. |
| [Phát hành](docs/MACOS_SIGNOFF.md) | Bản Debug và Release gốc, PCK không chứa mã nguồn Kotlin và ứng dụng macOS độc lập. | Chữ ký Developer ID, công chứng ứng dụng và CI từ xa vẫn cần xác minh. Các nền tảng khác nằm ngoài phạm vi hỗ trợ hiện tại. |

## Xuất và kiểm thử

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployReleaseMacos
```

Với trò chơi của bạn, hãy triển khai cả hai phiên bản thư viện trước khi xuất bằng cấu hình macOS arm64. Nếu không tải được, hãy kiểm tra thư viện trong `addons/godot-kotlin/bin/{debug,release}/` và đường dẫn trong `godot_kotlin.gdextension`. Các lệnh sau kiểm thử và xuất **dự án thử nghiệm của kho mã**.

```sh
python3 dev.py check --headless
python3 dev.py verify-native-only
python3 dev.py verify-debugger-break
python3 dev.py build-release
python3 dev.py export-macos
python3 dev.py export-macos-release
```

Nếu Godot 4.8 gặp sự cố khi thoát sau lần nhập đầu tiên hoàn tất ở chế độ không cửa sổ, hãy thử nhập lại một lần theo [dev.py](dev.py). Nếu lỗi lặp lại, hãy giữ cả hai nhật ký để điều tra.

## Chuyển từ C#

Hãy dùng tên riêng cho các hàm nạp chồng có cùng số đối số. Godot có thể chỉ công khai chữ ký C# đầu tiên. Với đối số bị bỏ qua, [công cụ hỗ trợ](examples/call-transfer/ExplicitArguments.cs) đọc giá trị mặc định đã biên dịch của các kiểu cơ bản được hỗ trợ. Xem [kiểm thử giữa hai ngôn ngữ](parity/call-transfer/run.py).

[Kiến trúc](docs/SPEC.md) · [Tính năng đã xác minh](docs/COMPLETED_CAPABILITIES.md) · [Việc còn lại](TODO.md) · [Hướng dẫn chi tiết cũ (tiếng Trung)](https://github.com/privchat/godot-kotlin/blob/ee6fd305556a36942e4a836622ab8e339bd0af01/README.md)

## Giấy phép và liên hệ

Copyright 2026 Shanghai Boyu Information Technology Co., Ltd.（上海博予信息技术有限公司）

[Apache License, Version 2.0](LICENSE) · [NOTICE](NOTICE)

Người liên hệ · 邹佳庆 (zoujiaqing) · [zoujiaqing@gmail.com](mailto:zoujiaqing@gmail.com)
