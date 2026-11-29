# 第 2 篇论文：两套 Linux 4.9 内核的构建与试启动

本文档属于项目实现材料。方案依据作者代码审计制定，不是论文已经验证的运行结果。当前只完成源码核查和脚本静态检查；尚未在 Linux 中编译，也没有生成可供实验使用的内核映像。

比较对象为完全公平调度器（Completely Fair Scheduler, CFS）和作者移植的 ULE 调度器（ULE Scheduler）。代码中 ULE 使用 `ktz` 命名。必须分别构建和启动两套内核（Kernel），不能在作者当前分支中通过 `sched_ktz_enabled=0` 获得可靠的 CFS 对照；原因见 [源码审计](source_audit_zh.md)。

## 1. 固定输入和输出

| 变体 | 源码提交（Commit） | 内核版本标识 |
|---|---|---|
| CFS | 上游 `v4.9`：`69973b830859bc6529a7a0468ba0d80ee5117826` | `4.9.0-paper02-cfs` |
| ULE | 作者 `loadbalancing`：`8e76f4826daadebce6e7f5fe9cbd48823fd403a0` | `4.9.0-paper02-ule` |

脚本使用固定提交下载源码压缩包，记录下载文件的 SHA-256 校验值（Secure Hash Algorithm 256-bit, SHA-256），但没有预置独立渠道发布的压缩包校验值。因此下载校验文件用于后续追溯，不能称为额外的真实性认证。

默认写入本目录的 `work/`：

```text
work/
  downloads/                 固定提交的源码压缩包
  sources/                   两份源码，不自动修改源码
  objects/                   编译中间文件
  logs/                      工具版本、配置比较和完整构建日志
  artifacts/
    common.config
    cfs/                     bzImage、System.map、config、模块包、校验值
    ule/                     同上
```

模块（Module）只安装到 `work/modules-stage/` 后打包。`build_kernels.sh` 不执行 `make install`，不写宿主 `/boot`、宿主 `/lib/modules`，也不修改 GRUB 引导器（GRand Unified Bootloader, GRUB）。

也支持预置已经独立核验的源码，以避免重复从 GitHub 下载。将两份源码放到以下位置，每份目录的 `.paper02-source-sha` 保存对应的完整提交标识和一个换行：

```text
<PAPER02_BUILD_ROOT>/sources/cfs-69973b830859bc6529a7a0468ba0d80ee5117826/
<PAPER02_BUILD_ROOT>/sources/ule-8e76f4826daadebce6e7f5fe9cbd48823fd403a0/
```

脚本发现目录和标记后，会检查必要构建文件并跳过源码下载。**该标记只是来源声明，不是整棵源码树的完整性验证。** 如果使用官方 Linux 4.9 归档加作者补丁重建 ULE，应另外保存官方归档校验、补丁应用日志，以及修改文件与作者固定提交的 Git 对象散列（Git Object Hash）比较结果。复现实验应以这些核验记录支撑源码来源，不能只展示标记文件。

## 2. 构建环境

目标环境为 Ubuntu 18.04 x86_64 和 GNU 编译器集合（GNU Compiler Collection, GCC）7。选择这一环境是为了降低旧源码与当前工具链（Toolchain）的差异，**不是已经确认可以编译成功的承诺**。

建议在独立、可丢弃的构建虚拟机（Virtual Machine, VM）内安装依赖。以下命令只是准备说明；脚本不会自动执行：

```bash
sudo apt-get update
sudo apt-get install build-essential gcc-7 binutils make libncurses5-dev \
  libssl-dev libelf-dev bc bison flex perl curl ca-certificates \
  xz-utils gzip tar kmod
```

Ubuntu 18.04 的软件源可用性必须在实际环境中检查；本项目没有验证具体镜像源。不要在 Windows 宿主机尝试执行这些命令。编译初次采用 `JOBS=2`，可根据虚拟机内存调整；完整源码、中间文件及两套模块应预留足够空间，并以实际构建日志确认用量。

作者代码中已有对 `include/linux/log2.h` 与 `tools/include/linux/log2.h` 的修改，上游 CFS 源码没有这些修改。它们可能与编译器兼容性有关，但本项目尚未观察到 GCC 7 的真实错误。因此脚本**不提前猜测或应用兼容性补丁（Compatibility Patch）**。如果构建失败，应先保存第一处编译错误，再针对错误确定修复；如修复属于通用兼容性问题，应尽可能对两套源码使用同样的修复并记录差异。

## 3. 构建命令和配置检查

```bash
cd /path/to/paper02/build
bash build_kernels.sh configure
JOBS=2 bash build_kernels.sh all
```

也可以分别构建；两种模式仍会先生成并比较双方配置：

```bash
JOBS=2 bash build_kernels.sh cfs
JOBS=2 bash build_kernels.sh ule
```

自定义输出目录和编译器时：

```bash
PAPER02_BUILD_ROOT=/work/paper02-build CC=gcc-7 HOSTCC=gcc-7 \
  JOBS=2 bash build_kernels.sh all
```

构建目录应使用不含空格的 Linux 路径。两套内核采用同一份基础配置：先对上游源码执行 `make defconfig`，再执行 `make kvm_guest.config`。已确认 Linux 4.9 存在后者及对应的构建目标。

脚本显式开启下列能力，并在配置依赖解析后检查关键项目确实为 `y`：

- 对称多处理（Symmetric Multiprocessing, SMP）及可加载模块。
- 虚拟输入输出（Virtual I/O, virtio）的 PCI、块设备和网络驱动；外围组件互连（Peripheral Component Interconnect, PCI）设备支持。
- 第四代扩展文件系统（Fourth Extended Filesystem, ext4）、设备临时文件系统（Device Temporary Filesystem, devtmpfs）、串口控制台（Serial Console）。
- 初始内存文件系统（Initial RAM Filesystem, initramfs）的加载及 gzip/xz 解压。
- 控制组（Control Group, cgroup）的处理器控制、处理器记账、处理器集合（CPU Set, cpuset）、公平组调度（Fair Group Scheduling）和 CFS 带宽控制（CFS Bandwidth Control）。

两套配置只允许 `CONFIG_LOCALVERSION` 不同。脚本将有效配置归一化后比较，其他项目不同就停止。相同配置不意味着 ULE 具有与 CFS 相同的 cgroup 实现；ULE 功能范围仍需实验验证。基于虚拟机的首次启动配置属于本组试跑设计，不能自动视为论文的完整实验配置。

成功构建只会证明编译通过。每个变体的 `build-metadata.txt` 会注明 `compiled_not_boot_tested`，不会将编译成功写成实验成功。

## 4. 在 Ubuntu 18.04 实验虚拟机中生成 initramfs

构建输出的 `modules-4.9.0-paper02-*.tar.gz` 还没有生成最终模块依赖信息。将某个变体的整个 `artifacts/cfs/` 或 `artifacts/ule/` 文件夹，以及 `make_initramfs_in_guest.sh`，复制到 Ubuntu 18.04 实验虚拟机内部。该虚拟机可以先用它原有的内核启动。

只在这台可丢弃的实验虚拟机里执行：

```bash
sudo apt-get install initramfs-tools kmod
sudo bash make_initramfs_in_guest.sh cfs /path/to/artifacts/cfs
sudo bash make_initramfs_in_guest.sh ule /path/to/artifacts/ule
```

这个辅助脚本会先确认正在虚拟机中运行，再验证构建产物校验值，写入**实验虚拟机**的 `/lib/modules/<版本>`、`/boot/config-<版本>` 和 `/boot/System.map-<版本>`，执行 `depmod`，再用 `mkinitramfs` 直接把 `initrd.img` 生成到相应产物文件夹。它不执行 `update-initramfs` 或 `update-grub`，以避免引导器更新钩子。这一步与完全不写宿主系统的构建脚本不同，应明确区分执行位置。

将生成的 `initrd.img` 复制回运行 QEMU 的环境。双方使用同一份根文件系统初始状态，建议各自制作独立磁盘副本或覆盖层（Overlay），避免前一轮实验改变后一轮的环境。不要同时让两个虚拟机写入同一个磁盘映像。

## 5. QEMU 直接加载内核

QEMU 是虚拟机模拟器。下列命令示意直接通过 `-kernel`、`-initrd` 和 `-append` 启动；实验内核不依赖客体磁盘内的引导器（Guest Bootloader）。Ubuntu 18 云映像（Cloud Image）必须已经完成账号和访问方式的初始化。

```bash
VARIANT=cfs
ARTIFACT=/path/to/artifacts/$VARIANT
DISK=/path/to/ubuntu18-$VARIANT.qcow2

qemu-system-x86_64 \
  -machine q35 -accel kvm -cpu host -smp 2 -m 4096 \
  -drive file="$DISK",if=virtio,format=qcow2 \
  -netdev user,id=net0,hostfwd=tcp::2222-:22 \
  -device virtio-net-pci,netdev=net0 \
  -kernel "$ARTIFACT/bzImage" \
  -initrd "$ARTIFACT/initrd.img" \
  -append 'root=LABEL=cloudimg-rootfs ro console=ttyS0,115200n8' \
  -nographic -no-reboot
```

运行 ULE 时将 `VARIANT=ule`，并选择对应磁盘与 `initrd.img`。设备型号也可以使用 `-machine pc`，但两种调度器必须保持一致。示例中的根分区标签必须在实际云映像中用 `lsblk -f` 或 `blkid` 核实；如果不匹配，应换成已验证的根分区 UUID。不能仅凭示例断言磁盘标签正确。

示例假定 Linux 宿主可用内核虚拟机（Kernel-based Virtual Machine, KVM）。Windows 宿主不能照搬 `-accel kvm -cpu host`：必须按当地 QEMU 的加速支持配置并记录。若改用软件模拟，只适合验证启动、脚本和数据链路，不宜直接用其速度评价论文中的调度性能。

启动后至少保留：

```bash
uname -a
cat /proc/cmdline
lscpu
dmesg
cat /proc/sys/kernel/sched_ktz_enabled    # 仅 ULE 应存在并为 1
```

上游 CFS 没有 `sched_ktz_enabled` 是预期行为。ULE 下不要写 `0` 尝试切换。先验证普通程序和测试脚本能够退出、日志可保存，再开始至少三次重复的正式性能实验。

## 6. 尚未验证的项目

目前没有完成 GCC 7 构建、模块加载、initramfs 生成、QEMU 启动、CPU 亲和性（CPU Affinity）设置和数据库竞争实验。以上命令是可审查的实现方案；只有实际运行日志才能把对应项目改为已验证。任何兼容性修复都应记录原错误、补丁、应用范围和重新验证结果。
