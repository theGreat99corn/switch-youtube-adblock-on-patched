import argparse
import re
import struct
from pathlib import Path

DEFAULT_JS = (
    b'(function(){var p=JSON.parse;JSON.parse=function(){'
    b'var r=p.apply(this,arguments),c,s;'
    b'if(r&&typeof r==="object"){delete r.adPlacements;delete r.adSlots;delete r.playerAds;'
    b'c=r.contents;s=c&&c.sectionListRenderer;'
    b'if(!s){c=c&&c.tvBrowseRenderer;c=c&&c.content&&c.content.tvSurfaceContentRenderer;'
    b's=c&&c.content&&c.content.sectionListRenderer}'
    b'if(s&&Array.isArray(s.contents))s.contents=s.contents.filter(function(x){'
    b'return !x.adSlotRenderer&&!x.tvMastheadRenderer})}return r}})();'
)

BASE_HOOK = bytearray.fromhex(
    "ff8301d1fe2f00f960ca42f9600300b4283c80d2e80300f9"
    "683b80d2e80700f96897009008913491e80b00f9280280d2"
    "e80f00f9280180d2e81300f96897009008013c91e81700f9"
    "28008052e83300b9e83700b9e8e30091e1030091e2630091"
    "e3031faaa7e0a397e8e3403968000036e02740f9cbf7ff97"
    "60621691fe2f40f9ff830191c0035fd6"
)


def encode_bl(pc: int, target: int) -> bytes:
    diff = target - pc
    if diff % 4 != 0 or not (-0x8000000 <= diff <= 0x7FFFFFC):
        raise ValueError(f"BL 범위 초과: 0x{pc:X} -> 0x{target:X}")
    insn = 0x94000000 | ((diff >> 2) & 0x03FFFFFF)
    return struct.pack("<I", insn)


def decode_bl(pc: int, insn: int) -> int | None:
    if (insn & 0xFC000000) != 0x94000000:
        return None
    imm26 = insn & 0x03FFFFFF
    if imm26 & 0x2000000:
        imm26 -= 0x4000000
    return pc + (imm26 << 2)


def encode_adrp_add(pc: int, target: int, reg: int = 8) -> tuple[bytes, bytes]:
    page_diff = ((target & ~0xFFF) - (pc & ~0xFFF)) >> 12
    if not (-0x100000 <= page_diff <= 0xFFFFF):
        raise ValueError(f"ADRP 범위 초과: 0x{pc:X} -> 0x{target:X}")
    immlo = page_diff & 0x3
    immhi = (page_diff >> 2) & 0x7FFFF
    adrp = 0x90000000 | (immlo << 29) | (immhi << 5) | reg
    add = 0x91000000 | ((target & 0xFFF) << 10) | (reg << 5) | reg
    return struct.pack("<I", adrp), struct.pack("<I", add)


def inspect_build_id(compressed_nso: Path, decompressed_nso: Path) -> str:
    for p in (compressed_nso, decompressed_nso):
        if p and p.exists():
            hdr = p.read_bytes()[:0x60]
            if hdr.startswith(b"NSO0"):
                stripped = hdr[0x40:0x60].rstrip(b"\x00")
                return stripped.hex().upper() if stripped else ""
    raise RuntimeError("유효한 NSO0 헤더를 찾지 못했습니다.")


def parse_nso_layout(nso: bytes) -> dict:
    if not nso.startswith(b"NSO0"):
        raise ValueError("유효한 압축 해제 NSO0 파일이 아닙니다.")
    t_foff, t_moff, t_size = struct.unpack("<III", nso[0x10:0x1C])
    r_foff, r_moff, r_size = struct.unpack("<III", nso[0x20:0x2C])
    d_foff, d_moff, d_size = struct.unpack("<III", nso[0x30:0x3C])
    return {
        "text": (t_foff, t_moff, t_size),
        "ro": (r_foff, r_moff, r_size),
        "data": (d_foff, d_moff, d_size),
    }


def mem_to_foff(layout: dict, addr: int) -> int:
    for seg in ("text", "ro", "data"):
        foff, moff, size = layout[seg]
        if moff <= addr < moff + size:
            return foff + (addr - moff)
    raise ValueError(f"메모리 오프셋 범위 초과: 0x{addr:X}")


def find_onload_hook(text: bytes, t_moff: int) -> tuple[int, int]:
    exact_add = b"\x60\x62\x16\x91"  # add x0, x19, #0x598
    exact_ldr = b"\x60\xca\x42\xf9"  # ldr x0, [x19, #0x590]
    pos = 0
    while True:
        idx = text.find(exact_add, pos)
        if idx == -1:
            break
        if idx % 4 == 0 and exact_ldr in text[max(0, idx - 0x40):idx + 0x20]:
            return t_moff + idx, 0x590
        pos = idx + 1

    for m in re.finditer(
        rb"\x60[\x02\x06\x0a\x0e\x12\x16\x1a\x1e\x22\x26\x2a\x2e\x32\x36\x3a\x3e][\x00-\x3f]\x91",
        text,
    ):
        off = m.start()
        if off % 4 != 0:
            continue
        insn = struct.unpack("<I", text[off:off + 4])[0]
        imm12 = (insn >> 10) & 0xFFF
        if imm12 >= 0x400 and imm12 % 8 == 0:
            web_off = imm12 - 8
            ldr_enc = struct.pack("<I", 0xF9400260 | ((web_off // 8) << 10))
            if ldr_enc in text[max(0, off - 0x40):off + 0x20]:
                return t_moff + off, web_off

    raise RuntimeError("BrowserModule::OnLoad 후킹 지점을 찾지 못했습니다.")


def find_string_xref_func(text: bytes, t_moff: int, ro: bytes, r_moff: int, keywords: list[bytes]) -> int:
    target_addrs = set()
    for kw in keywords:
        pos = 0
        while True:
            idx = ro.find(kw, pos)
            if idx == -1:
                break
            target_addrs.add(r_moff + idx)
            pos = idx + 1

    if not target_addrs:
        raise RuntimeError(f"문자열을 찾지 못했습니다: {keywords}")

    candidates = []
    for addr in target_addrs:
        target_page = addr & ~0xFFF
        page_off = addr & 0xFFF
        top16 = struct.pack("<H", (0x91000000 | (page_off << 10)) >> 16)

        pos = 0
        while True:
            hit = text.find(top16, pos)
            if hit == -1:
                break
            off = hit - 2
            pos = hit + 2
            if off < 4 or off % 4 != 0 or off + 4 > len(text):
                continue

            insn2 = struct.unpack("<I", text[off:off + 4])[0]
            if (insn2 & 0xFFC00000) != 0x91000000 or ((insn2 >> 10) & 0xFFF) != page_off:
                continue
            rn2 = (insn2 >> 5) & 0x1F

            for step in range(4, 28, 4):
                adrp_off = off - step
                if adrp_off < 0:
                    break
                insn1 = struct.unpack("<I", text[adrp_off:adrp_off + 4])[0]
                if (insn1 & 0x9F000000) == 0x90000000 and (insn1 & 0x1F) == rn2:
                    immlo = (insn1 >> 29) & 0x3
                    immhi = (insn1 >> 5) & 0x7FFFF
                    imm = (immhi << 2) | immlo
                    if imm & 0x100000:
                        imm -= 0x200000
                    pc = t_moff + adrp_off
                    if ((pc & ~0xFFF) + (imm << 12)) == target_page:
                        func_off = adrp_off
                        for back in range(adrp_off - 4, max(0, adrp_off - 0x120), -4):
                            binsn = struct.unpack("<I", text[back:back + 4])[0]
                            if binsn in (0xD65F03C0, 0xD65F0FFF):
                                func_off = back + 4
                                break
                        candidates.append((adrp_off - func_off, t_moff + func_off))
                    break

    if not candidates:
        raise RuntimeError("WebModule::ExecuteJavascript 함수 XREF를 찾지 못했습니다.")
    candidates.sort(key=lambda x: x[0])
    return candidates[0][1]


def find_operator_delete(nso: bytes, layout: dict, text: bytes, t_moff: int, exec_js_addr: int) -> tuple[int, str]:
    # 방법 1: MOD0 -> .dynamic 테이블 파싱
    mod0_rel = struct.unpack("<I", text[4:8])[0]
    mod0_off = mod0_rel if text[mod0_rel:mod0_rel + 4] == b"MOD0" else text.find(b"MOD0", 0, 0x2000)

    if mod0_off != -1:
        _, dyn_rel = struct.unpack("<4si", text[mod0_off:mod0_off + 8])
        dyn_mem = (t_moff + mod0_off) + dyn_rel
        dyn_foff = mem_to_foff(layout, dyn_mem)

        strtab_mem = symtab_mem = None
        rel_sections = []
        jmprel_mem = pltrelsz = None
        rela_mem = relasz = None

        pos = dyn_foff
        while pos + 16 <= len(nso):
            d_tag, d_val = struct.unpack("<QQ", nso[pos:pos + 16])
            pos += 16
            if d_tag == 0:
                break
            elif d_tag == 5:
                strtab_mem = d_val
            elif d_tag == 6:
                symtab_mem = d_val
            elif d_tag == 23:
                jmprel_mem = d_val
            elif d_tag == 2:
                pltrelsz = d_val
            elif d_tag == 7:
                rela_mem = d_val
            elif d_tag == 8:
                relasz = d_val

        if jmprel_mem and pltrelsz:
            rel_sections.append((jmprel_mem, pltrelsz))
        if rela_mem and relasz:
            rel_sections.append((rela_mem, relasz))

        if strtab_mem and symtab_mem and rel_sections:
            strtab_foff = mem_to_foff(layout, strtab_mem)
            symtab_foff = mem_to_foff(layout, symtab_mem)
            target_got = None

            for r_mem, r_sz in rel_sections:
                r_foff = mem_to_foff(layout, r_mem)
                for off in range(r_foff, r_foff + r_sz, 24):
                    r_offset, r_info, _ = struct.unpack("<QQq", nso[off:off + 24])
                    r_type = r_info & 0xFFFFFFFF
                    if r_type in (0x401, 0x402):  # GLOB_DAT or JUMP_SLOT
                        sym_idx = r_info >> 32
                        st_name = struct.unpack(
                            "<I", nso[symtab_foff + sym_idx * 24:symtab_foff + sym_idx * 24 + 4]
                        )[0]
                        end = nso.find(b"\x00", strtab_foff + st_name)
                        if nso[strtab_foff + st_name:end] == b"_ZdlPv":
                            target_got = r_offset
                            break
                if target_got is not None:
                    break

            if target_got is not None:
                # .text 전체에서 target_got를 분기하는 PLT 스텁 탐색
                for off in range(0, len(text) - 16, 4):
                    i0, i1, i2, i3 = struct.unpack("<IIII", text[off:off + 16])
                    if (i0 & 0x9F00001F) == 0x90000010:
                        immlo = (i0 >> 29) & 0x3
                        immhi = (i0 >> 5) & 0x7FFFF
                        imm = (immhi << 2) | immlo
                        if imm & 0x100000:
                            imm -= 0x200000
                        pc = t_moff + off
                        got_page = (pc & ~0xFFF) + (imm << 12)

                        # 스타일 1: adrp x16; ldr x17, [x16, #off]; (add x16); br x17
                        if (i1 & 0xFFC003FF) == 0xF9400211 and (i2 == 0xD61F0220 or i3 == 0xD61F0220):
                            if got_page + ((i1 >> 10) & 0xFFF) * 8 == target_got:
                                return pc, "PLT (dynamic)"
                        # 스타일 2: adrp x16; add x16, x16, #off; ldr x17, [x16]; br x17
                        if (i1 & 0xFFC003FF) == 0x91000210 and i2 == 0xF9400211 and i3 == 0xD61F0220:
                            if got_page + ((i1 >> 10) & 0xFFF) == target_got:
                                return pc, "PLT-ADD (dynamic)"

    # 방법 2: WebModule::ExecuteJavascript 호출부 직후 std::string 소멸자 BL 역추적
    for off in range(0, len(text) - 64, 4):
        insn = struct.unpack("<I", text[off:off + 4])[0]
        if decode_bl(t_moff + off, insn) == exec_js_addr:
            for step in range(4, 56, 4):
                winsn = struct.unpack("<I", text[off + step:off + step + 4])[0]
                if (winsn & 0xFFF80000) == 0x36000000:  # tbz wN, #0, ...
                    for bstep in (4, 8, 12, 16):
                        if off + step + bstep + 4 <= len(text):
                            binsn = struct.unpack("<I", text[off + step + bstep:off + step + bstep + 4])[0]
                            del_target = decode_bl(t_moff + off + step + bstep, binsn)
                            if del_target is not None:
                                return del_target, "Callsite std::string dtor"

    raise RuntimeError("operator delete (_ZdlPv) 주소를 찾지 못했습니다.")


def main():
    parser = argparse.ArgumentParser(description="switch-youtube-adblock 자동 이식 도구")
    parser.add_argument("compressed_main", type=Path, help="원본 압축 NSO (exefs\\main)")
    parser.add_argument("decompressed_main", type=Path, help="압축 해제된 NSO (main_new_dec)")
    parser.add_argument("--js", type=Path, default=Path("adblock.js"), help="adblock.js 경로")
    args = parser.parse_args()

    build_id = inspect_build_id(args.compressed_main, args.decompressed_main)
    print(f"[1/5] Build ID 확인 완료 : {build_id if build_id else '(없음 - 0x00 패딩 -> .ips 출력)'}")

    nso = args.decompressed_main.read_bytes()
    layout = parse_nso_layout(nso)
    t_foff, t_moff, t_size = layout["text"]
    r_foff, r_moff, r_size = layout["ro"]
    d_foff, d_moff, d_size = layout["data"]

    text = nso[t_foff:t_foff + t_size]
    ro = nso[r_foff:r_foff + r_size]

    js_bytes = (
        args.js.read_text(encoding="ascii").rstrip("\r\n").encode("ascii")
        if args.js and args.js.exists()
        else DEFAULT_JS
    )
    ro_payload = js_bytes + b"\x00[adblock]\x00"

    hook_mem_addr = (t_moff + t_size + 3) & ~3
    if r_moff - hook_mem_addr < len(BASE_HOOK):
        raise RuntimeError(f".text 끝 여유 공간 부족: {r_moff - hook_mem_addr}B")

    ro_payload_mem_addr = (r_moff + r_size + 3) & ~3
    if d_moff - ro_payload_mem_addr < len(ro_payload):
        raise RuntimeError(f".rodata 끝 여유 공간 부족: {d_moff - ro_payload_mem_addr}B")

    patch_mem_addr, web_off = find_onload_hook(text, t_moff)
    print(f"[2/5] BrowserModule::OnLoad     : 0x{patch_mem_addr:08X} (web_module_ = +0x{web_off:X})")

    exec_js_addr = find_string_xref_func(
        text, t_moff, ro, r_moff, [b"WebModule::ExecuteJavascript\x00", b"ExecuteJavascript\x00"]
    )
    print(f"[3/5] WebModule::ExecuteJS      : 0x{exec_js_addr:08X}")

    op_delete_addr, del_src = find_operator_delete(nso, layout, text, t_moff, exec_js_addr)
    print(f"[4/5] operator delete (_ZdlPv)  : 0x{op_delete_addr:08X} [{del_src}]")

    hook = bytearray(BASE_HOOK)
    hook[0x08:0x0C] = struct.pack("<I", 0xF9400260 | ((web_off // 8) << 10))
    hook[0x10:0x14] = struct.pack("<I", 0xD2800000 | (((len(js_bytes) + 6) & 0xFFFF) << 5) | 8)
    hook[0x18:0x1C] = struct.pack("<I", 0xD2800000 | ((len(js_bytes) & 0xFFFF) << 5) | 8)

    js_mem_addr = ro_payload_mem_addr
    loc_mem_addr = ro_payload_mem_addr + len(js_bytes) + 1

    adrp1, add1 = encode_adrp_add(hook_mem_addr + 0x20, js_mem_addr, 8)
    hook[0x20:0x24] = adrp1
    hook[0x24:0x28] = add1

    adrp2, add2 = encode_adrp_add(hook_mem_addr + 0x3C, loc_mem_addr, 8)
    hook[0x3C:0x40] = adrp2
    hook[0x40:0x44] = add2

    hook[0x64:0x68] = encode_bl(hook_mem_addr + 0x64, exec_js_addr)
    hook[0x74:0x78] = encode_bl(hook_mem_addr + 0x74, op_delete_addr)
    hook[0x78:0x7C] = struct.pack("<I", 0x91000260 | (((web_off + 8) & 0xFFF) << 10))

    branch_insn = encode_bl(patch_mem_addr, hook_mem_addr)

    records = [
        (t_foff + (patch_mem_addr - t_moff), branch_insn),
        (t_foff + (hook_mem_addr - t_moff), bytes(hook)),
        (r_foff + (ro_payload_mem_addr - r_moff), ro_payload),
    ]

    ips = bytearray(b"IPS32")
    for off, data in records:
        ips += struct.pack(">IH", off, len(data)) + data
    ips += b"EEOF"

    out_name = f"{build_id}.ips" if build_id else ".ips"
    out_path = Path(out_name)
    out_path.write_bytes(ips)

    print(f"[5/5] 생성 완료                 : {out_path.resolve()} ({len(ips)} bytes)")


if __name__ == "__main__":
    main()