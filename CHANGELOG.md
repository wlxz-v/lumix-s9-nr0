# Changelog

## v1.1.2 — 2026-12-06

- 网页连接诊断增强：WebSerial 置 DTR/RTS、错误翻译（端口占用/驱动独占/未选择/断线）、页面隐藏自动释放端口；Windows 环境提示 WebUSB 必 Access denied、桌面改用 WebSerial。
- 新增 `tools/comdiag.py` 与 `一键诊断串口.bat`：列端口、尝试打开 115200 并校验 DC-S9/0210，失败时打印占用排查清单。
- README 增补串口占用与 WebUSB/WebSerial 区分说明。

## v1.1.1 — 2026-12-06

- 网页顶部与 README 首部新增加粗警示：照片模式不可用（旧版 3DNR alpha=0 会导致像素不全 + 完全过曝），拍照/切模式前须先全部复原。
## v1.1.0 — 2026-12-06

- 网页激活器改为**在线跨平台**：同一页面内置 本机后端 / WebSerial / WebUSB CDC-ACM 三种连接方式，托管在 GitHub Pages 也能直接操作相机，无需本机 Python。
- Android（无 WebSerial）走内置纯 JS WebUSB CDC-ACM 驱动（04DA:FFFE）；桌面 Chrome/Edge 走 WebSerial。
- 页面自带补丁表与安装/复原引擎（preflight 原厂校验 + 回读），并保留守护模式与离线自检（补丁表结构校验）。
- 仍兼容本机 `web_server.py` 后端（CORS/PNA、/api/ping）。

## v1.0.2 — 2026-12-06

- 新增「守护模式」与 watch 命令：3DNR 组会被相机在切换模式/进入照片流水线时重载回原厂，守护每 3 秒检查并 POST /api/reapply 自动补回。
- 网页新增照片/切换模式警告：拍照前请全部复原；照片降噪按 sharp → nr2d 单组验证。
- nr3d / all 标记为 legacy 并默认拒绝安装（--allow-legacy 才可复现）：alpha=0 会冻结画面，照片路径实测像素不全 + 完全过曝。
- web_server.py 新增 /api/reapply，版本 1.0.2。

## v1.0.1 — 2026-12-06

- GitHub Pages 托管版可用：前端自动指向本机后端 http://127.0.0.1:8765，新增后端探测/重试与错误提示。
- 后端加 CORS / Private-Network 头与 GET /api/ping 健康检查；OPTIONS 预检返回 204。
- 修复托管页点「扫描串口」无反应（相对 /api/* 404 且静默失败）。

## v1.0.0 — 2026-12-06

- 首个公开分发版。
- 纯 RAM 单指令补丁：12 处 Milbeaut ISP 开关（3DNR 时域 / 2D 亮度色度降噪 / 在线 NR / 三频段锐化 + 边缘混合）。
- 两套入口：批处理一键向导（`一键启动_NR0解锁向导.bat`）与本地网页激活器（`启动网页激活器.bat` → http://127.0.0.1:8765/）。
- 结构化 API `tools/nr0_api.py`（selftest / status / install / uninstall / 串口识别 / 冷机开串口）。
- 5 个公开档位：allmax / sharp / nr2d / r2y / nr3dmax。
- 离线自检 12/12 通过（逐条比对原厂固件字节）。
- V-Log ISO12800 A/B 实测记录（时域噪声比 0.965，V-Log 原厂降噪已在地板）。
