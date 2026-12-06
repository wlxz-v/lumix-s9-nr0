# lumix-s9-nr0 — Panasonic LUMIX DC-S9 0% NR / 0% 锐化 解锁器

把 **LUMIX DC-S9 (FW 0210)** 机内 Milbeaut ISP 的 **3D 时域降噪 / 2D 亮度色度降噪 / 在线 NR / 三频段锐化**
通过 **纯 RAM 单指令补丁** 关到 0%，**零 Flash/eMMC 写入**，断电或一键卸载即 100% 恢复原厂。

两套入口任选：一个 **批处理一键向导**（双击即用），一个 **本地网页激活器**（浏览器界面，127.0.0.1，纯标准库后端）。

> ⚠️ **照片模式不可用（重要）**：安装旧版 3DNR `alpha=0` 方向（`nr3d` / `all`）后，进入**照片模式**会出现**像素不全 + 画面完全过曝**，恢复原厂后正常。本工具默认不再提供该方向；**拍照或切换模式前，请先“全部复原为原厂”**。照片降噪/锐化按 `sharp` → `nr2d` 单组逐一验证。

> 请先读 [安全铁律](#安全铁律) 与 [当前结论](#当前结论--重要说明)。本项目为设备所有者在自有设备上的固件研究工具。

## 功能一览

| 档位 profile | 作用 | 说明 |
| --- | --- | --- |
| `allmax`（推荐） | 0% 锐化 + 0% 2D 降噪 + 关 3DNR | 目标复合档：能关的全关 |
| `sharp` | 仅 0% 锐化 | 三频段边缘增强 (High/Medium/Low Edge) + Edge Blend |
| `nr2d` | 仅 0% 2D 降噪 | 亮度 Ynr + 色度 Color NR + 在线 CNR |
| `r2y` | 0% 锐化 + 0% 2D 降噪 | sharp + nr2d 合并 |
| `nr3dmax` | 仅关 3D 时域降噪 | 把 24bit alpha 顶到 0xFFFFFF（输出=当前帧，不做递归平均） |

底层共 **12 处单指令补丁**（每条只改 1 条 4 字节 AArch64 指令 / 8 字节对齐 qword），逐条 preflight 校验原厂字节、写入后回读校验。

## 两套入口

### 路径 A：批处理一键向导（推荐给普通用户）

双击 **`一键启动_NR0解锁向导.bat`**。它会：

1. 自动探测 DC-S9 FW0210 控制台串口（认 `Modelname: DC-S9` + `Version: 0210`）；
2. 列出档位让你选（默认 `allmax`）；
3. 逐条写入补丁并回读校验；
4. 进入实时菜单，可随时查状态 / 换档 / 全部复原。

无串口时向导提供 `e` 选项：冷机服务模式下把 RAM word `9340` 置 1 开启临时串口（同样零 Flash 写）。

离线自检（不连相机；有固件则逐字节比对，无固件则做补丁表静态校验）：

```
"一键启动_NR0解锁向导.bat" --self-check
```

### 路径 B：网页激活器（本机 / 在线跨平台）

双击 **`启动网页激活器.bat`** 打开本机页 `http://127.0.0.1:8765/`；也可以直接访问在线版 <https://wlxz-v.github.io/lumix-s9-nr0/>。同一份页面内置三种连接方式：

- **本机后端**：页面跑在 `localhost/127.0.0.1` 时，自动检测 `/api/ping`，走本机 Python 串口后端（免驱动、免 WebUSB）。
- **WebSerial**：桌面 Chrome / Edge（Windows / macOS / Linux / ChromeOS）在安全上下文下直接打开相机串口（115200 8N1）。
- **WebUSB CDC-ACM**：Android Chrome/Edge（OTG）等没有 WebSerial 的环境，用内置纯 JS CDC-ACM 驱动直连相机（04DA:FFFE），无需装 App。

在线版是**纯前端直连**：页面通过 WebSerial / WebUSB 直接向相机发 `dq/eq` 命令，无需本机 Python；所有数据只在浏览器与相机之间。必须满足：① 安全上下文（https 或 http://localhost，`file://` 不行）；② Chrome/Edge 89+；③ 相机已进服务/串口模式。iOS/iPadOS 受系统限制无法访问 USB 外设。

本机后端仍严格绑定 `127.0.0.1`、纯标准库，并带 CORS/Private-Network 头，供 https 托管页跨域调用。

## 快速开始（命令行）

```bash
# 1) 离线自检：有固件则 12 处 vs 原厂字节；无固件则补丁表静态校验
python tools/mlnr0.py selftest

# 2) 相机串口在线查状态
python tools/mlnr0.py --port COM3 status

# 3) 安装 allmax 复合档（RAM-only）
python tools/mlnr0.py --port COM3 --profile allmax install

# 3b) 需要长时间保持：守护模式（3 秒轮询，自动补回被相机重载的 3DNR 站点）
python tools/mlnr0.py --port COM3 --profile allmax watch

# 4) 录制后彻底复原（或直接断电）
python tools/mlnr0.py --port COM3 --profile allmax uninstall
```

一键向导对应的非交互参数：

```
python tools/quick_nr0.py --port COM4 --profile allmax      # 装完即退出
python tools/quick_nr0.py --port COM4 --uninstall           # 全部复原
python tools/quick_nr0.py --self-check                      # 离线自检
```

## 安全铁律

- **纯 RAM**：所有补丁只写相机运行内存（DRAM），**不写 Flash / eMMC**，不改固件文件。
- **双校验**：每处写入前先确认当前值等于原厂字节（preflight），写入后立即回读（readback），不一致即报错中止。
- **断电即复原**：RAM 补丁随断电彻底消失。也可以随时 `uninstall` 或网页点“全部复原”。
- **跨重连注意**：相机电池供电时，拔掉 USB 线**不会掉电**，补丁会跨重连保留。做对照实验前务必先 `uninstall` 确认回到 STOCK。
- **录制用实体键**：补丁激活后请用相机**实体红色录制键**录像（串口注入的 `S` 键不会触发录制）。

## 当前结论 / 重要说明

- **机制已坐实**：分区 06 内嵌 Socionext/Panasonic Milbeaut ISP 驱动，NR/锐化的每个开关都是**一条 4 字节 AArch64 指令**（写使能/混合寄存器）。共 12 处，全部经原厂固件逐字节核对。
- **V-Log 实测（ISO12800 A/B）**：`allmax` 与 `stock` 的视频码率比 1.000、时域噪声比 0.965，几乎无差 → **V-Log 原厂 3DNR 已在地板**（V-Log 本为保留调色余量、机内降噪极弱，0% 地板属正常）。详见 `docs/05_实测结果_Vlog.md`。
- **其它画风/照片：保留待验证**。Standard / Natural / Photo 等画风与照片路径机内降噪很重，补丁在这些路径上**很可能有明显效果**，尚未实测——这是本项目“别急着否定、继续保留”的核心理由。欢迎按 `docs/04_操作指南.md` 的受控协议补测并提 PR。

## 依赖

- **日常真机激活**：Python 3.8+，**无需任何第三方库**（串口走 Windows `ctypes`，不依赖 pyserial；无 pyusb）。
- **离线自检**：`capstone>=5.0.0`（仅 `selftest` 反汇编校验用）。
- **附属分析工具** `tools/analyze_clip.py`（可选，做录像噪声对比）：需 `numpy`、`Pillow` 与系统 `ffmpeg/ffprobe`。
- **固件对照文件**：见 `firmware/README.md`（自备、不入库；工具会自动在 `firmware/`、仓库根、当前目录及上级目录查找，也可用 `P06_PATH` 指定）。
- **相机**：DC-S9 FW 0210，服务模式控制台串口（HJ Shell，默认 115200 8N1）。

## 目录结构

```
lumix-s9-nr0/
├─ 一键启动_NR0解锁向导.bat     # 路径 A：批处理向导
├─ 启动网页激活器.bat           # 路径 B：本地网页激活器
├─ tools/
│  ├─ mlnr0.py                  # 主工具：12 处补丁 + profiles + selftest
│  ├─ nr0_api.py                # 结构化 API（向导/网页共用）
│  ├─ quick_nr0.py              # 批处理向导 CLI
│  ├─ web_server.py             # 网页激活器后端 (stdlib, 127.0.0.1)
│  ├─ mlprores.py               # 串口传输层 (dq/eq) + 服务模式
│  ├─ mlconsole.py / mlram.py   # 串口控制台 / 内存读写调试
│  ├─ comdiag.py                # 串口占用/身份一键诊断
│  ├─ mlservice.py/mlusb.py/mlwindrv.py  # 服务模式 USB 设备（开临时串口用）
│  ├─ mlbin.py                  # S9C1 载荷容器（mlprores 按需导入）
│  └─ analyze_clip.py           # 可选：录像时域/空间噪声分析
├─ web/index.html               # 网页激活器前端（自包含，无 CDN）
├─ docs/                        # 实现方法 / 反汇编 / 补丁表 / 操作指南 / 实测
├─ rawdata/                     # P06 身份、补丁站点原厂字节、patches.json
├─ tests/                       # V-Log A/B 实测记录
├─ firmware/README.md           # 固件文件说明（不入库）
└─ captures/                    # 录像/截图留档（不入库）
```

## 故障排查 / FAQ

- **找不到串口 / 未识别为 DC-S9**：确认相机固件 0210；进服务模式（关机后按住 **回放键 + AF-ON + 下方向键** 再拨电源开机）；先设临时串口再拔插 USB。
- **无固件时自检显示 STATIC PASS**：属正常——只做了补丁表静态校验；想要“12/12 逐字节”完整校验，按 `firmware/README.md` 放好固件或用 `P06_PATH` 指向（大小 36,127,440B、MD5 `048533a331de577fac2bbc2210198a17`）。
- **装完画面像“冻结/静止”**：说明用了旧的 `nr3d`（alpha=0=全递归平均=冻结）方向；本工具默认不含该档，请用 `allmax` / `nr3dmax`。
- **网页打不开 / 点“扫描串口”没反应**：托管页（github.io）需要本机后端在跑。先双击 `启动网页激活器.bat` 或运行 `python tools/web_server.py`，再刷新/点“重试连接”；若后端窗口报错或端口 8765 被占用，可改 `tools/web_server.py --port 其他端口`（并把页面里 LOCAL_BASE 改成同一端口）。

- **网页连接报 Access denied / Failed to open serial port**：两种含义不同。**WebUSB 在 Windows 必然 Access denied**——04DA:FFFE 由 usbser 驱动独占，WebUSB 无法 claim，这是预期；桌面请用 **WebSerial** 或本机后端，WebUSB 只用于 Android/Linux。**WebSerial 报 Failed to open serial port** 是 COM 口被独占：关闭串口助手/PuTTY/Arduino/本机后端，只留一个本页标签页，拔插相机再试。可双击 `一键诊断串口.bat`（或 `python tools/comdiag.py`）看端口能否打开及身份是否为 DC-S9/0210。
- **同一 COM 口只能一个程序打开**：网页里点了“断开”之外的标签页仍可能持有端口；诊断前先关闭其它页面与程序。页面已加 `pagehide/beforeunload` 自动释放端口、DTR/RTS 置位，失败时会给出具体占用提示。
- **拍照片像素不全 / 完全过曝**：用的是旧版 `nr3d`（alpha=0 时域冻结），照片路径会过曝/缺像素，恢复原厂即正常。改用 `allmax`/`nr3dmax`，**拍照前先点“全部复原为原厂”**；照片降噪按 `sharp` → `nr2d` 单组逐一验证。
- **装好一会儿又变回原厂（3DNR 组）**：相机切换模式或进入照片流水线会重载 3DNR 驱动页，把补丁重置。用 `python tools/mlnr0.py watch --profile allmax --port COMx`，或网页勾选「守护模式」，每 3 秒自动补回。

## 许可

MIT（见 `LICENSE`）。第三方与免责声明见 `THIRD_PARTY_NOTICES.md`。

本项目不附带任何厂商固件；固件由设备所有者自行从官方固件包提取，仅用于自有设备研究。
