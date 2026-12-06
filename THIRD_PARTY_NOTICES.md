# 第三方声明 / Third-Party Notices

本项目为独立研究工具，纯 Python 3 标准库实现（自检需要 capstone）。它不包含、不复制任何第三方源码；
它参考了公开的 Panasonic LUMIX 逆向研究（包括 GitHub 上的 s5-unlocker 等社区工作）的**方法论思路**，
代码与固件地址均为针对 DC-S9 (FW 0210) 独立分析与实测所得。

## 运行时依赖

- **capstone** (BSD-3-Clause)：仅用于 `mlnr0.py selftest` 的离线反汇编校验，可选。日常真机激活不需要。
- Python 3.8+ 标准库：其余全部功能均只依赖标准库（无 pyserial / 无 pyusb / 无 WebUSB 驱动）。

## 免责

本项目仅供设备所有者在自有设备上的固件研究与个人使用。所有补丁均为 **纯 RAM 运行**，不写 Flash/eMMC，
断电或执行 uninstall 即完全恢复原厂。使用者自行承担一切后果。
