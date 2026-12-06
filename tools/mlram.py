#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""mlram.py - S9 串口 RAM 直读写器（基于 HJ Shell 的 dq/eq/ed/ew/eb/db）。

为什么需要它：HJ Shell 本身就带内存读写原语，不必每次都做分支桩。
    db/ dw/ dd/ dq   读 1/2/4/8 字节（dq 一次回 16 字节，最划算）
    eb/ ew/ ed/ eq   写 1/2/4/8 字节
所以"一次性补丁"可以直接落到 VA 上，只有需要"每帧挂钩"的场合才用得着派发器。

用法
    python mlram.py read  0x11E007370 --count 8
    python mlram.py write 0x11E5AC000 0x1122334455667788
    python mlram.py patch 0x11C774A24 d503201f
    python mlram.py nop   0x11C774A24 --count 2
    python mlram.py poke  --file writes.json          # [{addr,hex}...]
    python mlram.py save  0x11E007370 --count 4 --out bak.json

注意
- 串口吞吐实测约 40 B/s（一次 dq 往返 ~0.65 s / 16 B），批量取数不可行；
  小窗口核对（几十字节）是它的正常用法。
- 写操作会立刻生效。无备份的写入自己负责。
"""
import argparse
import json
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mlconsole import Console, DUMP_RE  # noqa: E402

NOP = b"\x1f\x20\x03\xd5"


def _parse_int(s):
    return int(s, 0) if isinstance(s, str) else int(s)


def read_qwords(c, addr, count):
    out = []
    for i in range(count):
        cur = addr + 16 * i
        raw = c.command("dq %x " % cur, 1.5).decode("utf-8", "replace")
        m = DUMP_RE.search(raw)
        if not m:
            out.append((cur, None))
        else:
            out.append((cur, (int(m.group(2), 16), int(m.group(3), 16))))
    return out


def read_bytes(c, addr, length):
    n = (length + 15) // 16
    buf = bytearray()
    for cur, pair in read_qwords(c, addr, n):
        if pair is None:
            raise SystemExit("读失败 @0x%x" % cur)
        for v in pair:
            buf += struct.pack("<Q", v)
    return bytes(buf[:length])


def _write_chunk(c, addr, data):
    """按 8/4/2/1 宽度拆解，一个字面量一条命令。"""
    i = 0
    while i < len(data):
        addr_i = addr + i
        rest = len(data) - i
        if addr_i % 8 == 0 and rest >= 8:
            v = struct.unpack_from("<Q", data, i)[0]
            c.command("eq %x %x" % (addr_i, v), 0.6)
            i += 8
        elif addr_i % 4 == 0 and rest >= 4:
            v = struct.unpack_from("<I", data, i)[0]
            c.command("ed %x %x" % (addr_i, v), 0.6)
            i += 4
        elif addr_i % 2 == 0 and rest >= 2:
            v = struct.unpack_from("<H", data, i)[0]
            c.command("ew %x %x" % (addr_i, v), 0.6)
            i += 2
        else:
            c.command("eb %x %x" % (addr_i, data[i]), 0.6)
            i += 1


def write_bytes(c, addr, data, verify=True):
    _write_chunk(c, addr, data)
    if verify:
        back = read_bytes(c, addr, len(data))
        if back != data:
            print("验证失败 @0x%x" % addr)
            print("  期望 %s" % data.hex())
            print("  实际 %s" % back.hex())
            return False
        print("写入并验证 OK: 0x%x <- %s (%d B)" % (addr, data.hex(), len(data)))
    else:
        print("写入完成（未验证）: 0x%x <- %s" % (addr, data.hex()))
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM3")
    ap.add_argument("--baud", type=int, default=115200)
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("read")
    r.add_argument("address")
    r.add_argument("--count", type=int, default=1, help="16 字节块数")
    r.add_argument("--bytes", type=int, default=0, help="按字节数读（覆盖 count）")

    w = sub.add_parser("write")
    w.add_argument("address")
    w.add_argument("value")
    w.add_argument("--width", type=int, default=8, choices=[1, 2, 4, 8])
    w.add_argument("--no-verify", action="store_true")

    p = sub.add_parser("patch")
    p.add_argument("address")
    p.add_argument("hex")
    p.add_argument("--no-verify", action="store_true")

    n = sub.add_parser("nop")
    n.add_argument("address")
    n.add_argument("--count", type=int, default=1)
    n.add_argument("--no-verify", action="store_true")

    k = sub.add_parser("poke")
    k.add_argument("--file", required=True, help='JSON: [{"addr": "0x..", "hex": ".."} , ...]')

    s = sub.add_parser("save")
    s.add_argument("address")
    s.add_argument("--count", type=int, default=1)
    s.add_argument("--out", required=True)

    a = ap.parse_args()
    c = Console(a.port, a.baud, trace=False)
    try:
        c.command("", timeout=0.6)
        if a.cmd == "read":
            if a.bytes:
                data = read_bytes(c, _parse_int(a.address), a.bytes)
                for i in range(0, len(data), 16):
                    chunk = data[i:i + 16]
                    print("%016x  %-47s  %s" % (_parse_int(a.address) + i,
                                                " ".join("%02x" % b for b in chunk),
                                                "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)))
            else:
                for cur, pair in read_qwords(c, _parse_int(a.address), a.count):
                    if pair is None:
                        print("%016x  <no dump line>" % cur)
                    else:
                        print("%016x  %016x %016x" % (cur, pair[0], pair[1]))
        elif a.cmd == "write":
            addr = _parse_int(a.address)
            val = _parse_int(a.value)
            data = val.to_bytes(a.width, "little")
            ok = write_bytes(c, addr, data, not a.no_verify)
            raise SystemExit(0 if ok else 1)
        elif a.cmd == "patch":
            data = bytes.fromhex(a.hex.replace(" ", ""))
            ok = write_bytes(c, _parse_int(a.address), data, not a.no_verify)
            raise SystemExit(0 if ok else 1)
        elif a.cmd == "nop":
            data = NOP * a.count
            ok = write_bytes(c, _parse_int(a.address), data, not a.no_verify)
            raise SystemExit(0 if ok else 1)
        elif a.cmd == "poke":
            items = json.load(open(a.file, "r", encoding="utf-8"))
            bad = 0
            for it in items:
                data = bytes.fromhex(it["hex"].replace(" ", ""))
                if not write_bytes(c, _parse_int(it["addr"]), data, True):
                    bad += 1
            print("完成 %d 项，失败 %d 项" % (len(items), bad))
            raise SystemExit(1 if bad else 0)
        elif a.cmd == "save":
            addr = _parse_int(a.address)
            data = read_bytes(c, addr, a.count * 16)
            json.dump({"addr": "0x%x" % addr, "hex": data.hex()},
                      open(a.out, "w", encoding="utf-8"), indent=1)
            print("已保存 %d B -> %s" % (len(data), a.out))
    finally:
        c.close()


if __name__ == "__main__":
    main()
