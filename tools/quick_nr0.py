#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""quick_nr0.py — LUMIX DC-S9 (FW 0210) 0% NR / 0% 锐化 一键解锁向导（100% RAM-only）

纯 Python 3 标准库（零第三方依赖）。自动扫描 DC-S9 FW0210 控制台串口 -> 选档 ->
写入 12 处 ISP 单指令补丁（逐条 preflight + 回读校验）-> 用实体录制键录像 -> 卸载/断电复原。
"""
import argparse
import sys
import time

import nr0_api as A

LINE = "=" * 74


def banner():
    print(LINE)
    print("  LUMIX DC-S9 (FW 0210) 0% NR / 0% 锐化 一键解锁向导")
    print("  100% 纯 RAM 运行 · 零 Flash/eMMC 写入 · 断电或卸载即恢复原厂")
    print(LINE)


def show_profiles():
    print("可解锁档位（profile）：")
    for i, (code, desc) in enumerate(A.PUBLIC_PROFILES, 1):
        print("  [%d] %-8s %s" % (i, code, desc))
    print("  [9] uninstall 全部复原为原厂")


def choose_profile():
    while True:
        sel = input("请选择 [默认 1 = allmax]: ").strip() or "1"
        if sel == "9":
            return "ALL_UNINSTALL"
        if sel.isdigit() and 1 <= int(sel) <= len(A.PUBLIC_PROFILES):
            return A.PUBLIC_PROFILES[int(sel) - 1][0]
        for code, _d in A.PUBLIC_PROFILES:
            if sel == code:
                return code
        print("  输入无效，请重试。")


def wait_for_camera(preferred=None):
    while True:
        print("\n正在扫描 LUMIX DC-S9 控制台串口 ...")
        port, info = A.find_port(preferred)
        if port:
            print("  [已就绪] %s -> %s" % (port, info.replace("\n", " ")))
            return port
        ports = A.list_ports()
        if ports:
            print("  检测到串口（未识别为 DC-S9 FW0210）：")
            for p, d in ports:
                print("    %-6s %s" % (p, d))
        print("-" * 74)
        print("未检测到 DC-S9 串口。可选：")
        print("  - 输入 COM 号（如 COM4）强制尝试")
        print("  - 输入 e 尝试冷机一键开启临时串口（服务模式 04DA:2370，RAM 9340=1）")
        print("  - 输入 q 退出")
        print("  进入服务模式按键：关机后同时按住【回放键 + AF-ON + 下方向键】，再拨电源开机。")
        print("-" * 74)
        cmd = input("请输入: ").strip()
        low = cmd.lower()
        if low in ("q", "quit", "exit"):
            return None
        if low == "e":
            r = A.enable_serial()
            print("  " + (r.get("message") or r.get("error") or str(r)))
            if r.get("ok"):
                print("  请保持相机开机，拔掉再插上 USB-C 线，然后按回车继续扫描 ...")
                input()
            continue
        if cmd.upper().startswith("COM"):
            preferred = cmd.upper()


def print_tips(profile):
    print(LINE)
    print("  解锁完成（profile=%s）。" % profile)
    print("  录制：用相机实体红色录制键（数字键/串口注入的 S 不触发录制）。")
    print("  卸载：向导内选 [9]，或直接关闭相机电源（RAM 补丁随断电彻底消失）。")
    print("  注意：拔 USB 线不掉电时补丁会跨重连保留，做对照前请先卸载确认 stock。")
    print("  画风提示：V-Log 原厂降噪已在地板；Standard/Natural/照片路径请按 docs/04 补测。")
    print(LINE)


def interactive(port, profile):
    while True:
        print("\n实时控制（串口 %s，当前 %s）:" % (port, profile))
        print("  [1] 查看 12 处补丁状态")
        print("  [2] 切换/重新安装档位")
        print("  [3] 全部复原为原厂 (uninstall all)")
        print("  [4] 重新显示录制/卸载提示")
        print("  [0] 退出（可拔掉 USB 线，保持开机继续使用）")
        ch = input("请选择 [0-4]: ").strip()
        try:
            if ch == "1":
                r = A.status(port)
                pr = r["patches"]
                for x in pr:
                    print("   %-20s [%-5s] 0x%X = %s [%s]" % (x["name"], x["group"], int(x["va"], 16), x["cur"], x["state"]))
            elif ch == "2":
                show_profiles()
                p = choose_profile()
                if p == "ALL_UNINSTALL":
                    r = A.uninstall(port, "allmax")
                    print("\n".join(r["log"]))
                    print("  已复原 %d 处。" % r.get("restored", 0))
                else:
                    r = A.install(port, p)
                    print("\n".join(r["log"]))
                    print("  profile=%s 已安装 %d/%d。" % (p, r.get("applied", 0), r.get("total", 0)))
                    profile = p
                    print_tips(profile)
            elif ch == "3":
                if input("确认全部复原为原厂？[y/N]: ").strip().lower() in ("y", "yes"):
                    r = A.uninstall(port, "allmax")
                    print("\n".join(r["log"]))
                    print("  已复原 %d 处。" % r.get("restored", 0))
            elif ch == "4":
                print_tips(profile)
            elif ch == "0":
                print("再见！需要恢复原厂时关机或运行 uninstall 即可。")
                return 0
            else:
                print("请输入 0-4。")
        except Exception as e:
            print("[错误] %s" % e)


def selftest_cmd():
    r = A.selftest()
    if r.get("ok"):
        if r.get("firmware_found"):
            print("SELFTEST PASS: %d/%d patches verified against %s (%d B)" % (r["total"], r["total"], r["file"], r["size"]))
        else:
            tag = " + 反汇编" if r.get("disasm") else ""
            print("STATIC SELFTEST PASS: %d 处补丁表结构%s一致" % (r["total"], tag))
            print("  提示: 未找到分区06固件 → 已跳过固件字节校验。")
            print("        把固件放入 firmware/ 目录或设置 P06_PATH 后可做完整校验（见 firmware/README.md）。")
        return 0
    print("SELFTEST FAIL: %s" % r.get("error"))
    return 1


def main():
    ap = argparse.ArgumentParser(description="LUMIX DC-S9 FW0210 0% NR/锐化 一键解锁向导")
    ap.add_argument("--port", default=None, help="直接指定串口，如 COM4")
    ap.add_argument("--profile", default=None, choices=[c for c, _ in A.PUBLIC_PROFILES], help="非交互直接安装指定档位")
    ap.add_argument("--uninstall", action="store_true", help="非交互复原为原厂")
    ap.add_argument("--self-check", action="store_true", help="离线自检（需分区06固件文件）")
    args = ap.parse_args()

    if args.self_check:
        return selftest_cmd()

    banner()
    try:
        port = wait_for_camera(args.port)
        if not port:
            return 0
        if args.uninstall:
            r = A.uninstall(port, "allmax")
            print("\n".join(r["log"]))
            print("已复原 %d 处。" % r.get("restored", 0))
            return 0
        if args.profile:
            profile = args.profile
        else:
            show_profiles()
            profile = choose_profile()
            if profile == "ALL_UNINSTALL":
                r = A.uninstall(port, "allmax")
                print("\n".join(r["log"]))
                return 0
        r = A.install(port, profile)
        print("\n".join(r["log"]))
        print("profile=%s 已安装 %d/%d。" % (profile, r.get("applied", 0), r.get("total", 0)))
        print_tips(profile)
        if args.profile:
            return 0
        return interactive(port, profile)
    except KeyboardInterrupt:
        print("\n已中断。")
        return 130
    except Exception as e:
        print("[运行错误] %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
