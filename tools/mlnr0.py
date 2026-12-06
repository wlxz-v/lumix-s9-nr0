#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mlnr0.py — DC-S9 FW 0210 ISP 0% NR & 0% Sharpening RAM 补丁工具（100% RAM-only）

静态突破口（2026-12-06 反汇编 分区06_compress_pr_unpacked.bin 坐实）：
  Panasonic/Socionext Milbeaut ISP 硬件驱动（IM_R2Y_* / IM_CNR_OTF_* / IM_3DNR_*）
  全部位于分区 06，每块均通过独立 4 字节指令向硬件使能/混合寄存器写入控制位：
    [sharp]  三频段锐化 + 边缘混合（全部由上层 0x11CB7Fxxx 统一调用）：
      - IM_R2Y_Ctrl_HighEdge    @ 0x11D3DA060 : ldrb w3,[x1]      -> mov w3,#0   (EEHCTL bit0=0)
      - IM_R2Y_Ctrl_MediumEdge  @ 0x11D3DA644 : ldrb w6,[x1]      -> mov w6,#0   (EEMCTL bit0=0)
      - IM_R2Y_Ctrl_LowEdge     @ 0x11D3DAE54 : ldrb w6,[x1]      -> mov w6,#0   (EELCTL bit0=0)
      - IM_R2Y_Ctrl_EdgeBlend   @ 0x11D3DB9E8 : str w3,[x0,#0x3100] -> str wzr,[x0,#0x3100]
    [nr2d]   2D 亮度/色度降噪 + 在线亮度 NR：
      - IM_R2Y_Ctrl_Ynr         @ 0x11D3D9F18 : str w3,[x0,#0x2f00] -> str wzr,[x0,#0x2f00]
      - IM_R2Y_Ctrl_Color_NR    @ 0x11D3DBEFC : str w2,[x0,#0x3214] -> str wzr,[x0,#0x3214]
      - IM_CNR_OTF_Ctrl_Y       @ 0x11D3855CC : ldr w3,[x1]       -> mov w3,#0   (YSPR bit0=0)
    [nr3d]   3D 时域降噪（保持 TDNR 中断/DMA 正常运行，不跳过 IM_3DNR_Start）：
      - IM_3DNR_Set_Alpha       @ 0x11D37BA24 : ldrb w3,[x1]      -> mov w3,#1   (fixed alpha)
      - IM_3DNR_Set_Alpha       @ 0x11D37BA58 : str w2,[x0,#0x784] -> str wzr,[x0,#0x784] (alpha=0)

零 Flash 写入；每处严格按 8 字节对齐 qword 读改写，先校验原厂字节，断电或 uninstall 即恢复原厂。

用法：
  python 10_工具_CODE/mlnr0.py selftest
  python 10_工具_CODE/mlnr0.py status [--port COM3]
  python 10_工具_CODE/mlnr0.py install [--profile all|sharp|nr2d|nr3d|r2y] [--port COM3]
  python 10_工具_CODE/mlnr0.py uninstall [--profile allmax|sharp|nr2d|r2y|nr3dmax] [--port COM3]
  python 10_工具_CODE/mlnr0.py watch     [--profile allmax] [--port COM3] [--interval 0.5] [--seconds 0]
"""
import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mlprores as mp  # noqa: E402

P06_BASE = 0x11C336000

# (name, group, qaddr, hi_half, orig_qword, patch_qword, orig_asm_hint, patch_asm_hint)
PATCHES = [
    (
        "R2Y_HighEdge_OFF", "sharp",
        0x11D3DA060, 0,
        0xD36D1C0039400023, 0xD36D1C0052800003,
        "ldrb w3, [x1]", "mov w3, #0",
    ),
    (
        "R2Y_MediumEdge_OFF", "sharp",
        0x11D3DA640, 1,
        0x3940002638646862, 0x5280000638646862,
        "ldrb w6, [x1]", "mov w6, #0",
    ),
    (
        "R2Y_LowEdge_OFF", "sharp",
        0x11D3DAE50, 1,
        0x3940002638646862, 0x5280000638646862,
        "ldrb w6, [x1]", "mov w6, #0",
    ),
    (
        "R2Y_EdgeBlend_OFF", "sharp",
        0x11D3DB9E8, 0,
        0x79400423B9310003, 0x79400423B931001F,
        "str w3, [x0, #0x3100]", "str wzr, [x0, #0x3100]",
    ),
    (
        "R2Y_Ynr_OFF", "nr2d",
        0x11D3D9F18, 0,
        0x79400423B92F0003, 0x79400423B92F001F,
        "str w3, [x0, #0x2f00]", "str wzr, [x0, #0x2f00]",
    ),
    (
        "R2Y_ColorNR_OFF", "nr2d",
        0x11D3DBEF8, 1,
        0xB93214028B000060, 0xB932141F8B000060,
        "str w2, [x0, #0x3214]", "str wzr, [x0, #0x3214]",
    ),
    (
        "CNR_OTF_Y_OFF", "nr2d",
        0x11D3855C8, 1,
        0xB9400023B96D0002, 0x52800003B96D0002,
        "ldr w3, [x1]", "mov w3, #0",
    ),
    (
        "3DNR_AlphaSel_Fix", "nr3d",
        0x11D37BA20, 1,
        0x3940002354000248, 0x5280002354000248,
        "ldrb w3, [x1]", "mov w3, #1",
    ),
    (
        "3DNR_AlphaVal_Zero", "nr3d",
        0x11D37BA58, 0,
        0x52800000B9078402, 0x52800000B907841F,
        "str w2, [x0, #0x784]", "str wzr, [x0, #0x784]",
    ),
    (
        "3DNR_AlphaMax_B1", "nr3dmax",
        0x11D37BA40, 0,
        0x33001C6239400423, 0x33001C6252801FE3,
        "ldrb w3, [x1, #1]", "mov w3, #0xff",
    ),
    (
        "3DNR_AlphaMax_B2", "nr3dmax",
        0x11D37BA48, 0,
        0x33181C6239400823, 0x33181C6252801FE3,
        "ldrb w3, [x1, #2]", "mov w3, #0xff",
    ),
    (
        "3DNR_AlphaMax_B3", "nr3dmax",
        0x11D37BA50, 0,
        0x33101C2239400C21, 0x33101C2252801FE1,
        "ldrb w1, [x1, #3]", "mov w1, #0xff",
    ),
]

# 旧版 alpha=0 组（反向：画面冻结/最大时域降噪，且照片路径会过曝/缺像素），仅保留复现，默认拒绝安装。
LEGACY_PROFILES = {"nr3d", "all"}

PROFILES = {
    "sharp":    {"sharp"},
    "nr2d":     {"nr2d"},
    "nr3d":     {"nr3d"},        # 旧版: alpha=0 => 实测会冻结画面(=最大时域降噪/反向), 仅供复现
    "nr3dmax":  {"nr3dmax"},     # 修正版: alpha=0xFFFFFF => 输出=当前帧, 真正关 3DNR
    "r2y":      {"sharp", "nr2d"},
    "all":      {"sharp", "nr2d", "nr3d"},        # 旧版复合(含反向 alpha=0)
    "allmax":   {"sharp", "nr2d", "nr3dmax"},     # 目标: 真正 0% 降噪(2D关+3DNR关+锐化关)
}


def _select(profile: str):
    groups = PROFILES[profile]
    return [p for p in PATCHES if p[1] in groups]


def _extract_insn(qword: int, hi_half: int) -> int:
    return (qword >> 32) & 0xFFFFFFFF if hi_half else (qword & 0xFFFFFFFF)


def verify_static(use_disasm=True):
    """Validate the PATCHES table without the firmware image.

    Returns (ok, errors, rows, disasm_used). Checks 8-byte alignment, duplicate
    qaddrs, neighbor-instruction preservation, and (when capstone is available)
    that the orig/patch words disassemble to the documented mnemonics.
    """
    errors = []
    rows = []
    seen_qaddrs = set()
    md = None
    if use_disasm:
        try:
            from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
            md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
            md.detail = False
        except Exception:
            md = None

    for name, grp, qva, hi, orig_q, pat_q, o_hint, p_hint in PATCHES:
        if (qva & 7) != 0:
            errors.append(f"{name}: qaddr 0x{qva:x} not 8-byte aligned")
        if qva in seen_qaddrs:
            errors.append(f"{name}: duplicate qaddr 0x{qva:x}")
        seen_qaddrs.add(qva)
        if not (0 <= orig_q <= 0xFFFFFFFFFFFFFFFF) or not (0 <= pat_q <= 0xFFFFFFFFFFFFFFFF):
            errors.append(f"{name}: qword out of 64-bit range")
            continue
        other_o = _extract_insn(orig_q, 1 - hi)
        other_p = _extract_insn(pat_q, 1 - hi)
        if other_o != other_p:
            errors.append(f"{name}: neighbor instruction modified (0x{other_o:08x} -> 0x{other_p:08x})")
        site_va = qva + (4 if hi else 0)
        o_w = _extract_insn(orig_q, hi)
        p_w = _extract_insn(pat_q, hi)
        o_txt = p_txt = "?"
        if md is not None:
            o_ins = list(md.disasm(struct.pack("<I", o_w), site_va))
            p_ins = list(md.disasm(struct.pack("<I", p_w), site_va))
            if len(o_ins) != 1 or len(p_ins) != 1:
                errors.append(f"{name}: failed to disassemble")
            else:
                o_txt = f"{o_ins[0].mnemonic} {o_ins[0].op_str}".strip()
                p_txt = f"{p_ins[0].mnemonic} {p_ins[0].op_str}".strip()
                if o_txt != o_hint:
                    errors.append(f"{name}: orig asm {o_txt!r} != {o_hint!r}")
                if p_txt != p_hint:
                    errors.append(f"{name}: patch asm {p_txt!r} != {p_hint!r}")
        rows.append((name, grp, site_va, o_txt, p_txt))
    return (len(errors) == 0), errors, rows, (md is not None)


def cmd_selftest(_args):
    p06_path = mp._find_partition06()
    if p06_path:
        from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
        md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        with open(p06_path, "rb") as fh:
            p06 = fh.read()
        seen_qaddrs = set()
        for name, grp, qva, hi, orig_q, pat_q, o_hint, p_hint in PATCHES:
            assert (qva & 7) == 0, f"{name}: qaddr 0x{qva:x} not 8-byte aligned"
            assert qva not in seen_qaddrs, f"{name}: duplicate qaddr 0x{qva:x}"
            seen_qaddrs.add(qva)
            off = qva - P06_BASE
            assert 0 <= off <= len(p06) - 8, f"{name}: offset 0x{off:x} out of range"
            fw_q = struct.unpack_from("<Q", p06, off)[0]
            assert fw_q == orig_q, f"{name}: P06 mismatch 0x{fw_q:016x} != 0x{orig_q:016x}"
            other_o = _extract_insn(orig_q, 1 - hi)
            other_p = _extract_insn(pat_q, 1 - hi)
            assert other_o == other_p, f"{name}: neighbor instruction modified!"
            site_va = qva + (4 if hi else 0)
            o_w = _extract_insn(orig_q, hi)
            p_w = _extract_insn(pat_q, hi)
            o_ins = list(md.disasm(struct.pack("<I", o_w), site_va))
            p_ins = list(md.disasm(struct.pack("<I", p_w), site_va))
            assert len(o_ins) == 1 and len(p_ins) == 1, f"{name}: failed to disassemble"
            o_txt = f"{o_ins[0].mnemonic} {o_ins[0].op_str}".strip()
            p_txt = f"{p_ins[0].mnemonic} {p_ins[0].op_str}".strip()
            assert o_txt == o_hint, f"{name}: orig asm {o_txt!r} != {o_hint!r}"
            assert p_txt == p_hint, f"{name}: patch asm {p_txt!r} != {p_hint!r}"
            print(f"  [OK] {name:20s} ({grp:5s}) @ 0x{site_va:x}: {o_txt:24s} -> {p_txt}")
        print(f"SELFTEST PASS! ({len(PATCHES)}/{len(PATCHES)} patches verified against {os.path.basename(p06_path)})")
        return 0

    ok, errors, rows, disasm_used = verify_static(True)
    for name, grp, site_va, o_txt, p_txt in rows:
        print(f"  [OK] {name:20s} ({grp:5s}) @ 0x{site_va:x}: {o_txt:24s} -> {p_txt}")
    if not ok:
        for e in errors:
            print("  [FAIL] " + e)
        print(f"STATIC SELFTEST FAIL! ({len(errors)} issue(s) in patch table)")
        return 1
    tag = " + 反汇编" if disasm_used else ""
    print(f"STATIC SELFTEST PASS! ({len(PATCHES)}/{len(PATCHES)} patches: 补丁表结构{tag}一致)")
    print("  提示: 未找到分区06固件文件，已跳过固件原厂字节校验。")
    print("       把该文件放入 firmware/ 目录（见 firmware/README.md），或设置环境变量 P06_PATH，即可做完整校验。")
    return 0


def _check_camera(c, port):
    mp._cmd(c, "", 0.4)
    ver = mp._cmd(c, "version", 0.8)
    if "DC-S9" not in ver or "0210" not in ver:
        raise RuntimeError(f"Camera identity check failed on {port}: {ver!r}")


def cmd_status(args):
    c, port = mp._open_console(args.port)
    try:
        mp._cmd(c, "", 0.4)
        print(f"Port : {port}")
        for name, grp, qva, hi, orig_q, pat_q, _, p_hint in PATCHES:
            cur_q = struct.unpack("<Q", mp._dq_bytes(c, qva, 8))[0]
            st = "PATCHED" if cur_q == pat_q else ("STOCK" if cur_q == orig_q else "OTHER")
            print(f"  {name:20s} [{grp:5s}] 0x{qva:x} = 0x{cur_q:016x}  [{st}]")
    finally:
        c.close()
    return 0


def cmd_install(args):
    targets = _select(args.profile)
    c, port = mp._open_console(args.port)
    try:
        _check_camera(c, port)
        # Preflight: read & verify every single target before writing anything
        live_states = []
        for entry in targets:
            name, grp, qva, hi, orig_q, pat_q, _, _ = entry
            cur_q = struct.unpack("<Q", mp._dq_bytes(c, qva, 8))[0]
            if cur_q not in (orig_q, pat_q):
                raise RuntimeError(
                    f"Preflight mismatch at {name} (0x{qva:x}): got 0x{cur_q:016x}, expected stock 0x{orig_q:016x}")
            live_states.append((entry, cur_q))

        applied = 0
        for entry, cur_q in live_states:
            name, grp, qva, hi, orig_q, pat_q, _, p_hint = entry
            if cur_q == pat_q:
                print(f"  [SKIP] {name:20s} already PATCHED @ 0x{qva:x}")
                continue
            mp._eq_bytes(c, qva, struct.pack("<Q", pat_q))
            rb = struct.unpack("<Q", mp._dq_bytes(c, qva, 8))[0]
            if rb != pat_q:
                raise RuntimeError(f"Readback mismatch at {name} (0x{qva:x}): 0x{rb:016x} != 0x{pat_q:016x}")
            print(f"  [SET ] {name:20s} [{grp:5s}] @ 0x{qva:x} -> {p_hint}")
            applied += 1

        print(f"[{port}] mlnr0 profile='{args.profile}' INSTALLED & VERIFIED ({applied} newly patched, {len(targets)} total, 100% RAM-only).")
    finally:
        c.close()
    return 0


def cmd_uninstall(args):
    targets = _select(args.profile)
    c, port = mp._open_console(args.port)
    try:
        _check_camera(c, port)
        restored = 0
        for name, grp, qva, hi, orig_q, pat_q, o_hint, _ in targets:
            cur_q = struct.unpack("<Q", mp._dq_bytes(c, qva, 8))[0]
            if cur_q == orig_q:
                print(f"  [SKIP] {name:20s} already STOCK @ 0x{qva:x}")
                continue
            mp._eq_bytes(c, qva, struct.pack("<Q", orig_q))
            rb = struct.unpack("<Q", mp._dq_bytes(c, qva, 8))[0]
            if rb != orig_q:
                raise RuntimeError(f"Restore mismatch at {name} (0x{qva:x}): 0x{rb:016x} != 0x{orig_q:016x}")
            print(f"  [REST] {name:20s} [{grp:5s}] @ 0x{qva:x} -> {o_hint}")
            restored += 1
        print(f"[{port}] mlnr0 profile='{args.profile}' RESTORED TO STOCK ({restored} restored).")
    finally:
        c.close()
    return 0


def cmd_watch(args):
    """持续守护：每隔 interval 秒读回所有目标，发现被相机重置回原厂就立即重打。

    相机在切换拍摄模式 / 进入照片流水线时会重新初始化 3DNR 驱动代码页，
    把 0x11D37BA20 / 0x11D37BA58（以及同页其它站点）恢复成原厂字节，
    因此一次性写入无法长期保持；本命令用串口轮询做“自动补回”。
    """
    import time
    targets = _select(args.profile)
    c, port = mp._open_console(args.port)
    reapply = 0
    checks = 0
    try:
        _check_camera(c, port)
        print("[watch] %s profile=%s targets=%d interval=%ss (Ctrl+C 停止)" % (port, args.profile, len(targets), args.interval))
        while True:
            checks += 1
            for name, grp, qva, hi, orig_q, pat_q, _, _ in targets:
                cur = struct.unpack("<Q", mp._dq_bytes(c, qva, 8))[0]
                if cur == pat_q:
                    continue
                if cur == orig_q:
                    mp._eq_bytes(c, qva, struct.pack("<Q", pat_q))
                    rb = struct.unpack("<Q", mp._dq_bytes(c, qva, 8))[0]
                    ok = (rb == pat_q)
                    print("[%s] REAPPLY %-20s @ 0x%x -> %s" % (time.strftime("%H:%M:%S"), name, qva, "OK" if ok else "FAIL"))
                    if ok:
                        reapply += 1
                else:
                    print("[%s] WARN %s @ 0x%x 当前 0x%016x 非原厂/非补丁，跳过" % (time.strftime("%H:%M:%S"), name, qva, cur))
            if args.seconds and checks * args.interval >= args.seconds:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n[watch] 已停止。")
    finally:
        c.close()
    print("[watch] 检查 %d 轮，自动补回 %d 处。" % (checks, reapply))
    return 0


def main():
    ap = argparse.ArgumentParser(description="DC-S9 FW0210 ISP 0% NR & 0% Sharpening RAM patch")
    ap.add_argument("cmd", choices=["selftest", "status", "install", "uninstall", "watch"])
    ap.add_argument("--profile", default="all", choices=sorted(PROFILES.keys()),
                    help="Patch subset: sharp | nr2d | nr3d | r2y (sharp+nr2d) | all (default)")
    ap.add_argument("--port", default=None)
    ap.add_argument("--interval", type=float, default=0.5, help="watch 轮询间隔秒（默认 0.5）")
    ap.add_argument("--seconds", type=float, default=0, help="watch 运行秒数，0=直到 Ctrl+C")
    ap.add_argument("--allow-legacy", action="store_true", help="允许安装旧版 nr3d/all（alpha=0，照片会过曝，仅复现）")
    a = ap.parse_args()
    if a.cmd in ("install", "uninstall", "watch") and a.profile in LEGACY_PROFILES and not a.allow_legacy:
        print("[拒绝] profile='%s' 属于旧版 alpha=0 组（反向：画面冻结/最大时域降噪；照片路径会造成像素不全/过曝），已禁用。" % a.profile)
        print("       0%% 降噪请用 nr3dmax / allmax；确需复现请加 --allow-legacy。")
        return 2
    return {
        "selftest": cmd_selftest,
        "status": cmd_status,
        "install": cmd_install,
        "uninstall": cmd_uninstall,
        "watch": cmd_watch,
    }[a.cmd](a) or 0


if __name__ == "__main__":
    sys.exit(main())
