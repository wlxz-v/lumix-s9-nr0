# Changelog

## v1.0.0 — 2026-12-06

- 首个公开分发版。
- 纯 RAM 单指令补丁：12 处 Milbeaut ISP 开关（3DNR 时域 / 2D 亮度色度降噪 / 在线 NR / 三频段锐化 + 边缘混合）。
- 两套入口：批处理一键向导（`一键启动_NR0解锁向导.bat`）与本地网页激活器（`启动网页激活器.bat` → http://127.0.0.1:8765/）。
- 结构化 API `tools/nr0_api.py`（selftest / status / install / uninstall / 串口识别 / 冷机开串口）。
- 5 个公开档位：allmax / sharp / nr2d / r2y / nr3dmax。
- 离线自检 12/12 通过（逐条比对原厂固件字节）。
- V-Log ISO12800 A/B 实测记录（时域噪声比 0.965，V-Log 原厂降噪已在地板）。
