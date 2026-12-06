# tools/ — 可运行工具

| 文件 | 作用 | 关键用法 |
|---|---|---|
| mlnr0.py | **主工具**：12 处 ISP NR/锐化 RAM 补丁的 selftest/status/install/uninstall | `python mlnr0.py --port COM3 --profile allmax install` |
| mlprores.py | 传输层/固件定位（串口 open、dq/eq、_find_partition06、地址常量）；mlnr0 依赖 | 被 import；或 `mlprores.py selftest` |
| analyze_clip.py | PC 端 ffprobe+时域噪声分析，输出 tstd/码率/比值 | `python analyze_clip.py CLIP.MOV [BASE.MOV]` |
| mlconsole.py | 底层串口壳（HJ Shell）；mlram 依赖 | `python mlconsole.py --port COM3 cmd <name>` |
| mlram.py | RAM 读写/补丁/反汇编辅助（read/write/patch/nop/poke/save） | `python mlram.py --port COM3 read --addr ...` |

## 依赖
- pyserial（串口）、capstone（selftest 反汇编）；analyze_clip 另需 numpy、Pillow。
- 固件对照：分区06_...unpacked.bin；若不在默认路径，设环境变量 P06_PATH。

## profile 速记
- allmax = sharp+nr2d+nr3dmax（目标复合档：0%锐化+0%2D+关3DNR）
- sharp / nr2d / nr3dmax 单组；r2y=sharp+nr2d；nr3d/all 为含反向 alpha=0 的旧档（仅复现）。
