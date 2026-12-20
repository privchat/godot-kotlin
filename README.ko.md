# Godot Kotlin

[English](README.md) · [简体中文](README.zh-Hans.md) · [繁體中文](README.zh-Hant.md) · [日本語](README.ja.md) · **한국어** · [Deutsch](README.de.md) · [Français](README.fr.md) · [Tiếng Việt](README.vi.md)

**Kotlin/Native**로 Godot 2D 및 3D 게임, 씬 스크립트와 에디터 도구를 개발하세요. Godot Kotlin은 공식 GDExtension ABI와 ScriptLanguage 인터페이스를 통해 Godot 엔진과 통합됩니다. Gradle이 스크립트와 바인딩을 네이티브 라이브러리로 컴파일하므로 내보낸 게임에는 JVM이 필요 없습니다.

> **Apple Silicon Mac용 통합 프리뷰입니다.** 독립적으로 개발한 이 프로젝트의 목표는 **공식 Godot C# 개발 워크플로 100% 지원**입니다. 일부 기능에는 차이가 있습니다. [기능 비교표](docs/CSHARP_PARITY_MATRIX.md)와 [남은 작업](TODO.md)을 확인하세요.

[Godot 4.8-stable](tools.lock.json) · macOS arm64 · Kotlin/Native · GDExtension · [Apache-2.0](LICENSE)

## 빠른 시작

Xcode 명령줄 도구, Python 3, JDK 17 이상을 설치하세요. 아래 공식 파일 두 개를 `~/Downloads`에 내려받고 압축을 풀지 마세요. 처음 빌드할 때 Gradle, Kotlin/Native, LLVM을 내려받을 수 있습니다.

- [Godot_v4.8-stable_macos.arm64.zip](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_macos.arm64.zip)
- [Godot_v4.8-stable_export_templates.tpz](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_export_templates.tpz)

```sh
git clone https://github.com/privchat/godot-kotlin.git
cd godot-kotlin
python3 dev.py setup --from "$HOME/Downloads"
python3 dev.py build
python3 dev.py run
```

`setup`은 파일 크기와 SHA-256을 확인합니다. `build`는 디버그 라이브러리와 스크립트를 `test-project`에 배포합니다. `run`은 창을 열지 않고 기본 씬을 실행합니다. 에디터에서 보려면 `python3 dev.py editor`를 실행하세요.

**[Kotlin Dodge](examples/kotlin-dodge/README.md) 체험하기.** 아래 명령은 게임을 빌드하고 타이틀 화면에서 게임 오버를 거쳐 처음으로 돌아오는 과정을 자동으로 실행한 뒤 macOS 앱을 내보내 테스트합니다. [플레이어 입력과 충돌 처리](examples/kotlin-dodge/kotlin/dodge_player.kt)도 확인하세요.

```sh
python3 demo.py build
python3 demo.py play
python3 demo.py export
```

## 내 게임에 Kotlin 추가하기

### 1. 빈 Godot 프로젝트를 만들고 에디터를 닫으세요. `GAME`을 프로젝트의 절대 경로로 바꾸고 같은 터미널에서 저장소 루트를 기준으로 명령을 실행하세요. `scripts/`는 배포 전용으로 비워 두세요.

```sh
GAME="$HOME/Games/MyGame"
test -f "$GAME/project.godot" && (
  set -e
  mkdir -p "$GAME/addons" "$GAME/kotlin"
  touch "$GAME/kotlin/.gdignore"
  rsync -a --exclude=bin/ test-project/addons/godot-kotlin/ "$GAME/addons/godot-kotlin/"
)
```

### 2. 다음 코드를 `$GAME/kotlin/mover.kt`에 저장하기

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

### 3. 디버그 라이브러리 빌드 및 배포

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployDebugMacos
```

프로젝트를 열고 프로젝트 설정 → 플러그인에서 **Godot Kotlin**을 활성화한 뒤 Node2D에 `res://scripts/mover.kt`를 연결하세요. 텍스처가 있는 Sprite2D를 자식으로 추가하고 부모를 뷰포트 안에 배치하세요. 씬을 실행하면 스프라이트가 초당 100픽셀씩 오른쪽으로 이동합니다. 인스펙터의 `speed`로 속도를 바꿀 수 있습니다. `kotlin/`의 소스를 편집한 뒤 게임과 에디터를 닫고 다시 빌드해 여세요. 배포 시 `scripts/`의 파일이 덮어써질 수 있습니다.

## 모듈별 기능과 C# 비교

| 모듈 | 사용 가능한 기능 | 차이점과 제약 |
| --- | --- | --- |
| [스크립트](docs/M2_SCRIPT_LANGUAGE_ABI.md) | Node 및 Resource 스크립트, 생명 주기 콜백, 상속, 시그널, RPC, GDScript 상호 호출. | Godot에 공개하는 오버로드는 인수 개수로 구분해야 합니다. 모호한 선언은 생성 단계에서 거부됩니다. |
| [엔진 API](docs/API_SURFACE.md) | 타입이 지정된 클래스, 속성, 열거형, 벡터, 변환, Variant, 패킹 배열과 지원되는 List 및 Map 구조. | 개별 시그니처와 가상 메서드를 확인하세요. 깊게 중첩된 컨테이너에는 제약이 있습니다. |
| [게임플레이](examples/kotlin-dodge/README.md) | 씬, Control, HUD, InputMap, 2D·3D 물리 쿼리, 내비게이션, 타일맵과 멀티플레이어. | 네이티브 드래그 앤 드롭, 마우스 오버, 다중 창 포커스는 데스크톱 검증이 남아 있습니다. |
| [그래픽과 미디어](logs/development/stable-4.8-video-holds/README.md) | 카메라, 메시, 셰이더, 애니메이션 트리, 스켈레톤, 오디오와 동영상 재생. | 일부 프레임은 Metal 오프스크린 테스트를 통과했습니다. 실제 창 출력과 일부 장치 동작은 추가 검증이 필요합니다. |
| [리소스와 저장](parity/scene-transfer/README.md) | ResourceLoader, ResourceSaver, 백그라운드 로딩, 현지화와 `user://` 저장. | C# 저장 데이터를 이전하기 전에 정수 비트 폭, 열거형 매핑, 빈 슬롯과 기본값을 확인하세요. |
| [에디터 확장](docs/KOTLIN_RESOURCE_PREVIEW.md) | 인스펙터 노출 속성, 실행 취소 및 다시 실행, 도구, 메뉴, 임포터, glTF 콜백과 CPU 미리보기. | 일부 플랫폼 임포터, 기즈모 및 가상 메서드 콜백은 아직 검증 중입니다. |
| [코드 분석](binding/compiler-tools/editor-completion/README.md) | Kotlin PSI와 K2/FIR, 자동 완성, 타입 추론, 확장 멤버 검색과 KLIB 소스 탐색. | 의미 분석에는 컴파일러 호스트가 필요합니다. 이동 중 파일이 바뀌면 대상 위치가 무효화될 수 있습니다. |
| [디버깅](docs/CSHARP_PARITY_MATRIX.md) | 소스 중단점, 단계별 실행, 지역 변수, 조사식 및 프로파일링. | 인라인 단계 실행, 작업 스레드 식 평가, 혼합 호출 스택과 CodeLLDB 연동은 일부만 지원합니다. |
| [Git](docs/LINKED_PULL_RECOVERY.md) | 기록, 스테이징, 변경 비교, 충돌 미리보기 및 일부 Fetch와 Pull 작업. | 복잡한 디렉터리 충돌과 서브모듈 복구에는 제한이 있습니다. |
| [배포](docs/MACOS_SIGNOFF.md) | 네이티브 Debug 및 Release 빌드, Kotlin 소스를 제외한 PCK, 독립 실행형 macOS 앱. | Developer ID 서명, 공증, 원격 CI 검증이 남아 있습니다. 다른 플랫폼은 현재 지원 범위에 포함되지 않습니다. |

## 내보내기와 검증

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployReleaseMacos
```

내 게임은 두 종류의 라이브러리를 모두 배포한 뒤 macOS arm64 프리셋으로 내보내세요. 로드에 실패하면 `addons/godot-kotlin/bin/{debug,release}/`의 라이브러리와 `godot_kotlin.gdextension`의 경로를 확인하세요. 아래 명령은 저장소의 **테스트 프로젝트**를 검사하고 내보냅니다.

```sh
python3 dev.py check --headless
python3 dev.py verify-native-only
python3 dev.py verify-debugger-break
python3 dev.py build-release
python3 dev.py export-macos
python3 dev.py export-macos-release
```

Godot 4.8에서 최초 헤드리스 가져오기를 완료한 뒤 종료 시 충돌하면 [dev.py](dev.py)와 같이 한 번만 다시 시도하세요. 문제가 반복되면 두 로그를 보관하고 원인을 확인하세요.

## C#에서 이전하기

인수 개수가 같은 오버로드는 서로 다른 이름을 사용하세요. Godot이 첫 번째 C# 시그니처만 공개할 수 있습니다. [이전 도우미](examples/call-transfer/ExplicitArguments.cs)는 지원되는 기본 타입에서 생략된 인수의 컴파일 시 기본값을 읽습니다. [언어 간 테스트](parity/call-transfer/run.py)를 참고하세요.

[설계 사양](docs/SPEC.md) · [검증된 기능](docs/COMPLETED_CAPABILITIES.md) · [남은 작업](TODO.md) · [이전 상세 안내서(중국어)](https://github.com/privchat/godot-kotlin/blob/ee6fd305556a36942e4a836622ab8e339bd0af01/README.md)

## 라이선스 및 연락처

Copyright 2026 Shanghai Boyu Information Technology Co., Ltd.（上海博予信息技术有限公司）

[Apache License, Version 2.0](LICENSE) · [NOTICE](NOTICE)

담당자 · 邹佳庆 (zoujiaqing) · [zoujiaqing@gmail.com](mailto:zoujiaqing@gmail.com)
