## Thank You mikey820 for your Wonderful Work! Feel free to use it as you like!!

# Nintendo Switch YouTube ad-block patch

A small, build-specific Atmosphère IPS patch for the official YouTube app on Nintendo Switch. It suppresses video ad placements and removes TV masthead/ad-slot renderers while leaving ordinary player and browse data alone.

The repository contains no Nintendo or YouTube executable. Only the original 653-byte IPS32 patch and its source.

## Supported build

| Item | Value |
| --- | --- |
| YouTube version | Patched 2.0.0 (v26214) |
| Title ID | `05003A400C3DA000` |
| Build ID | `00000000000000000000000000000000` |
| Original NSP SHA-256 | `e45a0fa3e9eae411d1c8bfe73912018a1d5a7a4881d48048f8a94c53cb731014` |
| IPS32 SHA-256 | `ffaca67689d422cf70e160fc898d31fc857dde19dc6924c593868ec006de7221` |

## Install

1. Download the Atmosphère ZIP from the [latest release](https://github.com/theGreat99corn/switch-youtube-adblock-on-patched/releases/latest).
2. Extract the ZIP to the root of your Switch SD card.
3. Boot Atmosphère and launch YouTube.

The installed patch should be at:

```text
SD:/atmosphere/exefs_patches/YouTubeAdBlock/.ips
```

## Updates

I will do my very best to keep this patch up to date as YouTube releases new builds. If ad-free YouTube is especially important to you, consider setting **System Settings → System → Auto-Update Software** to **Off** and updating YouTube manually if you want after a compatible patch is released.

The Switch may still offer an update when you launch YouTube while connected to the internet. Do not accept that update or the patch will not work

## How it works

The patch adds a narrow hook to Cobalt's browser load path and runs a short script before YouTube handles API responses. The script wraps `JSON.parse`, removes `adPlacements`, `adSlots`, and `playerAds`, then filters `adSlotRenderer` and `tvMastheadRenderer` entries from supported TV browse layouts. The hook and script fit in the original NSO's page-alignment gaps, allowing Atmosphère to apply them directly without redistributing or replacing the executable.

---------------------------------------------------------------------------

# 닌텐도 스위치 유튜브 광고 차단 패치
닌텐도 스위치 공식 유튜브 앱용 빌드 전용 Atmosphère IPS 패치입니다. 영상 광고 재생를 억제하고 TV 마스트헤드 및 ad-slot 렌더러를 제거하지만, 일반 플레이어와 브라우즈 데이터는 그대로 유지합니다.

이 레포지토리는 닌텐도나 유튜브가 제작한 어떠한 파일도 포함되어 있지 않습니다. 653바이트 IPS32 패치와 그 소스만 포함됩니다.

## 적용 빌드

| Item | Value |
| --- | --- |
| YouTube 버전 | Patched 2.0.0 (v26214) |
| Title ID | `05003A400C3DA000` |
| Build ID | `00000000000000000000000000000000` |
| Original NSP SHA-256 | `e45a0fa3e9eae411d1c8bfe73912018a1d5a7a4881d48048f8a94c53cb731014` |
| IPS32 SHA-256 | `ffaca67689d422cf70e160fc898d31fc857dde19dc6924c593868ec006de7221` |

## 설치 방법

1. 소스코드의 Atmosphère 폴더 내부의 .ips 파일을 다운로드하세요.
2. SD의 다음 위치에 .ips 파일을 넣으세요.
```text
SD:/atmosphere/exefs_patches/YouTubeAdBlock/.ips
```
3. YouTube 앱(게임)을 실행시키면 바로 적용됩니다.

## 업데이트
원본 레포(Upstream)의 개발자는 YouTube에서 새 버전을 출시할 때마다 이 패치를 최신 상태로 유지하기 위해 최선을 다하겠다고 합니다. 광고 없는 유튜브가 특히 중요하다면, 시스템 설정 → 시스템 → 자동 업데이트 소프트웨어를 끄고, 호환 패치가 나온 후에 수동으로 유튜브를 업데이트하는 것을 권장한다고 하는데, 이 버전의 경우 Patched 기반이라 상관없습니다.

인터넷에 연결된 상태에서 유튜브를 실행하면 스위치가 여전히 업데이트를 제공할 수 있습니다. 그 업데이트나 패치가 작동하지 않을 것이라고 받아들이지 마라고 하네요.

## 작동 원리
이 패치는 코발트의 브라우저 로드 경로에 좁은 후크를 추가하고, 유튜브가 API 응답을 처리하기 전에 짧은 스크립트를 실행합니다. 스크립트는 JSON.parse를 감싸고, adPlacements, adSlots, playerAds를 제거한 뒤, 지원되는 TV 브라우징 레이아웃에서 adSlotRenderer와 tvMastheadRenderer 항목을 필터링합니다. 후크와 스크립트는 원래 NSO 페이지 정렬의 빈 공간에 맞춰져 있어, Atmosphère가 실행 파일을 재배포하거나 교체하지 않고도 바로 적용할 수 있습니다.
