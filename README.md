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
| Original NSO SHA-256 | `e45a0fa3e9eae411d1c8bfe73912018a1d5a7a4881d48048f8a94c53cb731014` |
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
