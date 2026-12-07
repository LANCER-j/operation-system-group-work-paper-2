> Historical record from PR #3, original date 2026-10-11. This is not the current experiment status. Use the [current README](../../../README.md) and [integration record](../../pr3-integration.md) for v1.0.

# 构建脚本验证记录

日期：2026-10-11。

执行环境为 Windows 上 Codex 附带的 GNU Bash 5.2.37，程序文件名为 `sh.exe`。这不是 Linux 内核构建环境。

已实际执行的检查：

1. `sh -n build_kernels.sh`：退出码 0，Bash 语法检查通过。
2. `sh -n make_initramfs_in_guest.sh`：退出码 0，Bash 语法检查通过。
3. `sh build_kernels.sh --help`：退出码 0，显示用法。
4. `sh build_kernels.sh configure`：退出码 1，按预期拒绝非 Linux x86_64 环境，提示“需要 Linux x86_64 构建环境；不能在 PowerShell 或 Git Bash 直接构建。”未进入下载、配置或编译阶段。

源代码文件的配置目标、关键开关及调度切换问题已通过 GitHub 读取核实，见 `source_audit_zh.md`。

这些检查只能证明语法、帮助输出和平台保护分支的行为。Linux 编译、模块包、初始内存文件系统（Initial RAM Filesystem, initramfs）、QEMU 启动与论文性能实验均未在本记录中声称通过。
