#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nr0_api.py — 0% NR/锐化 RAM 补丁的结构化 API（供批处理向导 / 本地 Web 激活器共用）。

全部基于 mlnr0.py 的 PATCHES/PROFILES 与 mlprores.py 的串口传输层（dq/eq），
纯 Python 3 标准库；install 前逐条 preflight 校验原厂字节，写入后逐条回读校验。
"""
import os
import struct
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import mlnr0 as M  # noqa: E402
import mlprores as mp  # noqa: E402
import mlconsole  # noqa: E402

# UI / 向导对外暴露的 profile（nr3d/all 为含反向 alpha=0 的旧档，仅内部复现，不显示）
PUBLIC_PROFILES = [
    ("allmax", "0% 锐化 + 0% 2D 降噪 + 关 3DNR（目标复合档，推荐）"),
    ("sharp",  "仅 0% 锐化（三频段 EE + 边缘混合）"),
    ("nr2d",   "仅 0% 2D 降噪（亮度 + 色度 + 在线 NR）"),
    ("r2y",    "0% 锐化 + 0% 2D 降噪"),
    ("nr3dmax","仅关 3D 时域降噪（alpha 顶到 0xFFFFFF）"),
]


def _dqq(c, qva):
    return struct.unpack("<Q", mp._dq_bytes(c, qva, 8))[0]


def list_ports():
    ports = mlconsole.list_ports()
    def rank(it):
        dl = it[1].lower()
        return (0 if ("usb" in dl or "modem" in dl or "cdc" in dl) else 1, it[0])
    return sorted(ports, key=rank)


def probe_s9(port):
    c = None
    try:
        c = mlconsole.Console(port, 115200, trace=False)
        mp._cmd(c, "", 0.4)
        ver = mp._cmd(c, "version", 0.9)
        if "DC-S9" not in ver or "0210" not in ver:
            ver = mp._cmd(c, "version", 0.9)
        ok = ("DC-S9" in ver and "0210" in ver)
        return ok, ver.strip()
    except Exception as e:
        return False, str(e)
    finally:
        if c is not None:
            c.close()


def find_port(preferred=None):
    cands = [(preferred, "user")] if preferred else list_ports()
    for p, _d in cands:
        ok, info = probe_s9(p)
        if ok:
            return p, info
    return None, None


def status(port):
    c, _p = mp._open_console(port)
    try:
        mp._cmd(c, "", 0.4)
        rows = []
        for name, grp, qva, hi, orig, pat, oa, pa in M.PATCHES:
            cur = _dqq(c, qva)
            st = "PATCHED" if cur == pat else ("STOCK" if cur == orig else "OTHER")
            rows.append({"name": name, "group": grp, "va": "0x%X" % qva,
                         "cur": "0x%016X" % cur, "state": st})
        return {"ok": True, "port": port, "patches": rows}
    finally:
        c.close()


def install(port, profile):
    if profile not in M.PROFILES:
        raise ValueError("unknown profile: %s" % profile)
    if profile in getattr(M, "LEGACY_PROFILES", set()):
        raise ValueError("profile '%s' 属旧版 alpha=0（照片会过曝/缺像素），已禁用；请用 allmax / nr3dmax" % profile)
    targets = M._select(profile)
    c, _p = mp._open_console(port)
    log = []
    try:
        M._check_camera(c, port)
        states = []
        for entry in targets:
            name, grp, qva, hi, orig, pat, oa, pa = entry
            cur = _dqq(c, qva)
            if cur not in (orig, pat):
                raise RuntimeError("preflight mismatch @ %s (0x%X): got 0x%016X need stock 0x%016X" % (name, qva, cur, orig))
            states.append((entry, cur))
        applied = 0
        for entry, cur in states:
            name, grp, qva, hi, orig, pat, oa, pa = entry
            if cur == pat:
                log.append("SKIP %s already PATCHED" % name)
                continue
            mp._eq_bytes(c, qva, struct.pack("<Q", pat))
            rb = _dqq(c, qva)
            if rb != pat:
                raise RuntimeError("readback mismatch @ %s" % name)
            log.append("SET  %s [%s] -> %s" % (name, grp, pa))
            applied += 1
        return {"ok": True, "port": port, "profile": profile, "applied": applied, "total": len(targets), "log": log}
    finally:
        c.close()



def reapply(port, profile):
    """守护用：把被相机重置回原厂的站点立即补回；返回本次补回的名单。"""
    if profile not in M.PROFILES:
        raise ValueError("unknown profile: %s" % profile)
    if profile in getattr(M, "LEGACY_PROFILES", set()):
        raise ValueError("profile '%s' 属旧版 alpha=0，已禁用" % profile)
    targets = M._select(profile)
    c, _p = mp._open_console(port)
    fixed = []
    try:
        M._check_camera(c, port)
        for name, grp, qva, hi, orig, pat, oa, pa in targets:
            cur = _dqq(c, qva)
            if cur == orig:
                mp._eq_bytes(c, qva, struct.pack("<Q", pat))
                if _dqq(c, qva) == pat:
                    fixed.append(name)
        return {"ok": True, "port": port, "profile": profile, "reapplied": fixed}
    finally:
        c.close()


def uninstall(port, profile):
    if profile not in M.PROFILES:
        raise ValueError("unknown profile: %s" % profile)
    if profile in getattr(M, "LEGACY_PROFILES", set()):
        raise ValueError("profile '%s' 属旧版 alpha=0，已禁用" % profile)
    targets = M._select(profile)
    c, _p = mp._open_console(port)
    log = []
    try:
        M._check_camera(c, port)
        restored = 0
        for name, grp, qva, hi, orig, pat, oa, pa in targets:
            cur = _dqq(c, qva)
            if cur == orig:
                log.append("SKIP %s already STOCK" % name)
                continue
            mp._eq_bytes(c, qva, struct.pack("<Q", orig))
            if _dqq(c, qva) != orig:
                raise RuntimeError("restore mismatch @ %s" % name)
            log.append("REST %s [%s] -> %s" % (name, grp, oa))
            restored += 1
        return {"ok": True, "port": port, "profile": profile, "restored": restored, "log": log}
    finally:
        c.close()


def selftest():
    """离线校验：有固件则逐字节核对 12 处 orig qword；无固件则做补丁表静态校验。"""
    p06 = mp._find_partition06()
    if p06:
        with open(p06, "rb") as fh:
            data = fh.read()
        n = 0
        for name, grp, qva, hi, orig, pat, oa, pa in M.PATCHES:
            off = qva - M.P06_BASE
            if off < 0 or off > len(data) - 8:
                return {"ok": False, "firmware_found": True, "error": "offset out of range @ %s" % name}
            fw = struct.unpack_from("<Q", data, off)[0]
            if fw != orig:
                return {"ok": False, "firmware_found": True, "error": "mismatch @ %s 0x%016X != 0x%016X" % (name, fw, orig)}
            n += 1
        return {"ok": True, "firmware_found": True, "static": False, "verified": n,
                "total": len(M.PATCHES), "file": os.path.basename(p06), "size": len(data)}

    ok, errors, _rows, disasm = M.verify_static(True)
    if not ok:
        return {"ok": False, "firmware_found": False, "error": "; ".join(errors[:3]) or "patch table invalid"}
    return {"ok": True, "firmware_found": False, "static": True, "verified": 0,
            "total": len(M.PATCHES), "disasm": disasm, "file": None, "size": 0,
            "note": "未找到分区06固件文件：已完成补丁表/反汇编静态校验；把固件放入 firmware/ 或设 P06_PATH 可做固件字节校验。"}


def enable_serial():
    """可选：冷机服务模式(04DA:2370)下把 RAM word 9340 置 1 以开启临时调试串口（零 Flash 写）。"""
    try:
        import mlservice
    except Exception as e:
        return {"ok": False, "error": "mlservice 不可用: %s" % e}
    try:
        with mlservice.open_single_s9() as dev:
            st = mlservice.read_probe_state(dev)
            if st["model_id"] != "DSCD641":
                return {"ok": False, "error": "机型不匹配: %r" % st["model_id"]}
            if st["w_10"] != 0 or st["w_11"] != 0:
                return {"ok": False, "error": "EEPROM 保存区 9340 非零，已中止"}
            if st["w_live"] == 1:
                return {"ok": True, "already": True, "message": "RAM 9340 已是 1，串口已开启"}
            ack = dev.exchange(mlservice.pkt_selector(1), 0x01)
            if ack != b"\x00" * 10:
                return {"ok": False, "error": "selector 非零 ACK: %s" % ack.hex(" ")}
            after = dev.read_cbw(mlservice.pkt_config(0x10, True))
            exp = bytearray(st["cfg_live"]); exp[0x680] = 1; exp[0x681] = 0
            if after != bytes(exp):
                return {"ok": False, "error": "RAM 写后比对失败"}
            return {"ok": True, "already": False, "message": "仅改 RAM 0x680 (9340=1)，EEPROM 零改动。请拔插 USB 线等待串口上线。"}
    except Exception as e:
        return {"ok": False, "error": "未检测到服务模式设备或失败: %s" % e}


if __name__ == "__main__":
    import json, argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["selftest", "ports", "enable-serial"])
    ap.add_argument("--port")
    a = ap.parse_args()
    if a.cmd == "selftest":
        print(json.dumps(selftest(), ensure_ascii=False))
    elif a.cmd == "ports":
        print(json.dumps([{"port": p, "desc": d} for p, d in list_ports()], ensure_ascii=False))
    elif a.cmd == "enable-serial":
        print(json.dumps(enable_serial(), ensure_ascii=False))
