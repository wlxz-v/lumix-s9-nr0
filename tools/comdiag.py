#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""comdiag.py - LUMIX S9 串口连接诊断（Windows，无需第三方库）

用法:
    python tools\comdiag.py
    python tools\comdiag.py --port COM3

做四件事:
  1. 列出注册表里所有串口（HARDWARE\DEVICEMAP\SERIALCOMM）
  2. 逐个尝试以独占方式打开 115200 8N1，报告成功/失败原因
  3. 打开成功的端口发 version，校验相机身份（DC-S9 / 0210）
  4. 打开失败时打印占用排查清单（WebSerial/本机后端最常见的失败就是这一步）
"""
import argparse, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
try:
    import mlconsole as C
except Exception as e:
    print("无法导入 tools/mlconsole.py:", e)
    sys.exit(2)

COMMON_HOLDERS = ["putty.exe", "arduino.exe", "arduino ide.exe", "Code.exe",
                  "python.exe", "pythonw.exe", "teraterm.exe", "realterm.exe",
                  "mpu.exe", "serial.exe", "comassistant.exe", "sscom.exe",
                  "xshell.exe", "mobaxterm.exe", "msedge.exe", "chrome.exe"]


def list_holders():
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"],
                             capture_output=True, text=True, timeout=8).stdout
    except Exception:
        return []
    rows = []
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 2 and parts[0].lower() in COMMON_HOLDERS:
            rows.append((parts[0], parts[1]))
    return rows


def try_port(dev):
    """返回 (ok, detail)。"""
    try:
        c = C.Console(dev, 115200, trace=False)
    except OSError as e:
        msg = str(e)
        if "failed: 5" in msg:
            return False, "ACCESS_DENIED(5) — 端口被其它进程独占，或驱动/设备未就绪"
        if "failed: 2" in msg:
            return False, "FILE_NOT_FOUND(2) — 端口不存在（相机已断开/已退出服务模式）"
        return False, msg
    try:
        c.write("\r"); time.sleep(0.2)
        c.write("version\r"); time.sleep(0.7)
        data = c.read(timeout=0.5, idle=0.25)
        text = data.decode("utf-8", "replace") if isinstance(data, bytes) else str(data)
        ok = ("DC-S9" in text) and ("0210" in text)
        return True, ("身份正确 DC-S9 / 0210" if ok else "已打开，但未读到 DC-S9 / 0210") + " | 回显: " + repr(text[:160])
    except Exception as e:
        return True, "已打开，但读取失败: %s" % e
    finally:
        try: c.close()
        except Exception: pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", help="只测这一个端口，例如 COM3")
    a = ap.parse_args()

    ports = C.list_ports()
    print("=" * 62)
    print(" LUMIX S9 串口诊断  (115200 8N1)")
    print("=" * 62)
    if not ports:
        print("未发现任何串口。")
        print(" - 相机是否已进入服务模式？(关机后按住 回放 + AF-ON + 下 再开机，然后插 USB)")
        print(" - 设备管理器应出现 “USB 串行设备 (COMx)”，VID_04DA&PID_FFFE")
        return 3

    print("发现串口:")
    for dev, name in ports:
        print("  %-6s  %s" % (dev, name))
    print("")

    targets = [(a.port, "")] if a.port else ports
    any_ok = False
    for dev, _ in targets:
        ok, detail = try_port(dev)
        print("[%s] %s" % ("OK" if ok else "FAIL", dev))
        print("      " + detail)
        any_ok = any_ok or ok

    if not any_ok:
        print("")
        print("全部端口打不开。优先按这个顺序排查：")
        print("  1) 关闭所有可能占用串口的程序（串口助手 / PuTTY / Arduino / 厂商工具 / 另一个浏览器标签页）")
        print("  2) 关闭本项目的本机后端（占用时会锁住 COM 口）：停止 启动网页激活器.bat / web_server.py")
        print("  3) 只保留一个本页标签页；旧标签页可能仍持有 WebSerial 端口")
        print("  4) 拔掉相机 USB，等 3 秒再插；仍失败则重进服务模式")
        print("  5) 仍报 Access denied：重启电脑可清掉僵死的 usbser 句柄")
        print("")
        print("当前可能相关的进程：")
        rows = list_holders()
        if rows:
            for n, pid in rows:
                print("  %-28s PID %s" % (n, pid))
        else:
            print("  (未列出常见串口程序)")
        print("")
        print("提示：Windows 桌面不要用 WebUSB —— 04DA:FFFE 由 usbser 驱动独占，必然 Access denied。请用 WebSerial 或本机后端。")
        return 1

    print("")
    print("诊断完成：至少一个端口可打开。网页里选 WebSerial（桌面）或本机后端即可。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
