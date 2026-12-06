# firmware/ — 固件文件（不入库，自备）

`tools/mlnr0.py selftest`、`tools/quick_nr0.py --self-check` 与网页激活器的“离线自检”会尽量找到
**DC-S9 FW 0210 的分区 06** 解包文件，用来逐条核对 12 处补丁的原厂字节（只读校验，不改固件）。

**真机激活不需要固件文件** —— 真机路径只经串口读写相机 RAM。固件文件只用于离线“完整性校验”。

## 两种自检模式

- **完整校验（有固件）**：把分区06文件放到本目录（`firmware/`）或用 `P06_PATH` 指向它，
  自检会逐字节比对 12 处原厂 qword，输出 `SELFTEST PASS! (12/12 ...)`。
- **静态校验（无固件）**：未找到固件时不会报错退出，而是校验补丁表的 8 字节对齐、重复地址、
  邻指令保留，以及（若装了 capstone）原厂/补丁指令的反汇编助记符是否与文档一致，
  输出 `STATIC SELFTEST PASS! ... 已跳过固件原厂字节校验`。

## 需要的文件

| 项 | 值 |
| --- | --- |
| 文件名 | `分区06_压缩主程序LZ4解压_compress_pr_unpacked.bin`（可重命名，保持内容一致） |
| 大小 | 36,127,440 字节 |
| MD5 | `048533a331de577fac2bbc2210198a17` |
| 内部基址 P06_BASE | `0x11C336000` |

## 自动查找顺序

工具会依次在这些位置查找（无需手动配置即可命中常见布局）：

1. 环境变量 `P06_PATH` / `P06_FILE` / `PART06_PATH`
2. 仓库内 `firmware/`
3. 兼容旧布局 `20_固件数据_FIRMWARE/`
4. 仓库根目录、当前工作目录
5. 仓库的上级目录中的 `20_固件数据_FIRMWARE/` 或 `firmware/`

匹配规则：先按文件名，再按含 `compress_pr`/`分区06`/`partition06` 的 `*.bin`，
最后按大小等于 36,127,440 字节的任意 `*.bin`。

## 手动指定

```
set P06_PATH=D:\path\to\分区06_压缩主程序LZ4解压_compress_pr_unpacked.bin
python tools\mlnr0.py selftest
```

PowerShell：`$env:P06_PATH="D:\path\to\...bin"; python tools\mlnr0.py selftest`

## 自行获取

固件由设备所有者从 Panasonic 官方固件包（DC-S9 版本 2.10）中自行提取；本项目不附带、不分发任何厂商固件。
解包步骤与社区公开做法一致（LZ4 解压主程序分区）。请遵守当地法律与厂商条款，仅用于自有设备研究。
