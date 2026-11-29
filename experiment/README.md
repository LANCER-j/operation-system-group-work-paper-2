# 第二篇论文：单核心竞争实验包

本包对应《The Battle of the Schedulers: FreeBSD ULE vs. Linux CFS》正文第 89–91 页，目标是比较完全公平调度器（Completely Fair Scheduler, CFS）与作者移植到 Linux 的 ULE 调度器（ULE Scheduler）。**目前代码完成静态检查和离线计数器测试；完整 Linux 环境中的编译、数据库启动及两种调度器实验仍待实测。** 本目录不包含实测结果。

论文链接：<https://www.usenix.org/system/files/conference/atc18/atc18-bouron.pdf>。作者代码：<https://github.com/JBouron/linux/tree/loadbalancing>，核实的提交编号（Commit ID）为 `8e76f4826daadebce6e7f5fe9cbd48823fd403a0`。

## 范围与偏差

论文第 5.1 节让单线程 Fibo 先运行 7 秒，随后启动使用 80 线程的 Sysbench 数据库读写工作负载（Workload），均绑定同一个核心并运行至完成。图 1 横轴为经过时间（Elapsed Time），纵轴为累计处理器时间（CPU Time）。表 2 的 Fibo 160/158 秒按图 1 应理解为累计 CPU 时间，不能写成墙钟完成时间（Wall-clock Completion Time）。

本包的 Fibo 是自行实现的固定计算量程序；MySQL 5.7、Sysbench 1.0、单表、10,000 行、10,000 个事件、128 MB 缓冲池及关闭性能模式均为本项目补充的设置。论文未给出这些精确参数，也未公开本次找到的资源中的原始实验驱动脚本。因此本包属于**对论文机制的缩小范围复现**，不能声称完整复现原论文数值。默认 Fibo 使用 `N=40`、100 次重复；先测时长，再在正式比较前固定两侧相同计算量，确保 Fibo 晚于数据库结束，不根据结果调参以迎合论文。

两应用分别放入等权控制组（Control Group, cgroup），其 CPU 权重 `cpu.shares` 都是 1024，并且不设硬配额（Quota）。Sysbench 客户端及 `mysqld` 服务端属于同一个数据库组。论文未说明具体分组结构；这是为实现应用间公平竞争而明确补充的设计。ULE 不支持与 CFS 相同的组公平语义，这是待比较的调度差异。说明见 [CFS 官方文档第 7 节](https://www.kernel.org/doc/Documentation/scheduler/sched-design-CFS.txt)。

若运行于虚拟机（Virtual Machine, VM）或全系统模拟器（Full-system Emulator），必须记录外层调度、虚拟磁盘和处理器模拟造成的影响，不能把绝对性能直接推广到原论文物理机器。当前实验客体使用 4 个虚拟核心；脚本要求至少 2 个可用核心，在核验目标核心后把控制与采样程序固定到另一个核心（默认目标为 0 时通常选择 1），待测程序仍全部绑定目标核心。实际控制程序亲和性记录在 `environment.json` 中。正式分析必须报告采样间隔及剩余测量开销。

## 环境要求

仅在为本项目准备的隔离 Linux 客体系统中以 root 运行。目标用户空间为 Ubuntu 18.04，具备 Python 3.6 或更新版本、GCC、MySQL 5.7 服务端及客户端、Sysbench 1.0。本脚本不安装软件、不启动或关闭系统数据库服务、不修改已有数据库、不修改任何调度系统参数（sysctl）。

两种可启动内核（Kernel）须使用以下版本标记：

| 实验 | `uname -r` 要求 | 运行时核验 |
|---|---|---|
| CFS | `4.9.*-paper02-cfs` | `/proc/sys/kernel/sched_ktz_enabled` 必须不存在 |
| ULE | `4.9.*-paper02-ule` | 该文件必须存在且内容为 `1` |

不能把作者 ULE 内核的开关改成 `0` 来充当 CFS。核验失败时脚本直接退出；`--smoke` 也不会绕过核验。

作者 ULE 源码中的运行时间记账（Runtime Accounting）存在问题：`update_curr_ktz()` 为空，可能使 Linux 提供的进程 CPU 计数和 CPU 时钟无法增长。**默认使用 `--accounting trace`：在两种内核上都用内核函数跟踪设施（Function Tracer, ftrace）的公共 `sched_switch` 事件重建 CPU 运行区间，不修改调度器。** 跟踪会产生额外开销，必须在报告中说明；出现事件丢失时不能接受该轮测量。

这里的跟踪累计值更准确的名称是被调度在核心上的时间（Scheduled On-CPU Time）。相邻切换事件的时差可能包含其间的中断处理或外层虚拟化停顿，不完全等同于内核账本中扣除这些时间后的 CPU 计数。它用于比较运行机会及停滞模式；两种调度器必须统一使用该方法，并在报告中写明测量口径差异。

脚本会在任何数据库实验之前，单独运行 `Fibo(36)` 十次作为能力探针（Capability Probe），同时保存 `/proc` 计数、进程 CPU 时钟和跟踪重建值。跟踪模式只在跟踪 CPU 时间至少增长一个时钟滴答（Clock Tick）时继续；若原始 `/proc` 或进程 CPU 时钟为零，将明确记录警示，后续不能用于性能统计。`--accounting proc` 仅用于计数器核验，要求两种原始计数均增长，不应用来与跟踪模式混合比较。小测试也执行能力探针。零计数不能当作饥饿证据，也不会用墙钟时间代替 CPU 时间。

需要已挂载的 cgroup v1 CPU 控制器（CPU Controller），并启用 `CONFIG_CGROUPS`、`CONFIG_CGROUP_SCHED` 和 `CONFIG_FAIR_GROUP_SCHED`。在纯实验客体中若尚未挂载，可由环境搭建者设置：

```bash
mkdir -p /sys/fs/cgroup/cpu
mount -t cgroup -o cpu cpu /sys/fs/cgroup/cpu
```

不要在已经挂载的控制器上重复执行。脚本自动识别 `/proc/mounts`，找不到时退出。每轮只创建并清理自己命名的 `paper02_*` 子组。

MySQL 使用新建的权限为 0700 的临时目录、独立 Unix 域套接字（Unix Domain Socket），并禁止传输控制协议（Transmission Control Protocol, TCP）监听。无密码 root 初始化仅用于这个短暂、隔离的实验实例。所有数据库文件在该实例停止后清理；原始文本日志保留。若客体启用了限制自定义数据目录的 AppArmor 安全策略（AppArmor Security Policy），请环境搭建者为隔离实验实例提供恰当权限；本脚本不会修改系统安全策略。

## 使用方法

小规模贯通测试（Smoke Test）仅测试工作流程，使用 4 线程、100 行、20 个事件、0.05 秒启动间隔和缩小 Fibo；不能计入课程要求的三次正式重复：

```bash
sudo bash run_experiment.sh --scheduler cfs --accounting trace --output /root/paper02-results/cfs-smoke --smoke
```

正式实验默认 3 轮；输出目录必须是新目录。启动 CFS 内核后运行第一条，再启动 ULE 内核运行第二条。两种内核使用相同用户空间、程序版本和设置：

```bash
sudo bash run_experiment.sh --scheduler cfs --accounting trace --output /root/paper02-results/cfs-main
sudo bash run_experiment.sh --scheduler ule --accounting trace --output /root/paper02-results/ule-main
python3 summarize.py /root/paper02-results/cfs-main /root/paper02-results/ule-main > comparison.json
```

新输出目录的命名与程序校验共同避免覆盖已有结果。正式轮次命名为 `CFS_r01` 至 `CFS_r03`、`ULE_r01` 至 `ULE_r03`；小测试名称带 `SMOKE`。

延伸实验（Extension Experiment）只改变线程数，例如 `--threads 20`、`40`、`80`、`128`，其余设置保持一致且每种条件至少 3 轮。用新的输出目录保存每种条件。自建工作量或运行参数需要变更时，**两种调度器都必须重新执行完整比较**。

## 文件与数据含义

- `fibo.c`：固定斐波那契计算量（Fixed Fibonacci Work）；输出自测 CPU 时间、墙钟时间和校验值。编译选项保存在 `build.json`，其中也记录源码及可执行程序的 SHA-256 安全散列值（Secure Hash Algorithm 256-bit, SHA-256）。
- `run_experiment.py`：环境核验、独立数据库准备、启动及清理。任一轮失败立即保留错误并退出，不把缺失值填成结果。
- `cpu_accounting_probe.json`：测量能力探针结果。失败表示测量前提不成立，此时尚未运行论文工作负载组合。
- `sample_cpu.py`：读取 `/proc/<pid>/stat` 的用户态及内核态 CPU 计数，按进程而非逐线程相加，避免重复计数；读取进程结束前的最终计数后才回收进程。启动数据库工作之前已消耗的准备时间从 MySQL 计数中扣除。
- `trace_cpu.py`：在独立跟踪实例（Tracing Instance）中记录调度切换、任务创建与退出信息；根据进程及线程谱系识别待测任务，并重建同一核心上的运行时间。使用 `mono` 时钟，与 Python 的 `time.monotonic()` 对齐。数据库准备期不计入测量区间。
- `cpu_samples.csv`：逗号分隔值（Comma-separated Values, CSV）文件；在默认跟踪模式中存放跟踪重建值。`elapsed_s` 为从本轮测量开始经过的时间；`database_cpu_s` 是同一时刻 `mysql_cpu_s + sysbench_cpu_s`。MySQL 在 Fibo 的前导期以及 Sysbench 结束后的后台 CPU 时间仍按实记录，因此用 `run.json` 的数据库启动/结束标记划定竞争区间。
- `proc_raw_cpu_samples.csv`：跟踪模式下仍保存的原始 `/proc` 计数，元数据（Metadata）明确标记不用于正式分析。其零值不能替代 `cpu_samples.csv`，汇总程序不会读取这个文件计算性能。
- `run.json`、`fibo.json`、`sysbench_run.log`：分别保存真实过程状态、Fibo 自测值及 Sysbench 原始输出。跟踪模式的 Fibo CPU 时间来自跟踪累计值，墙钟时间来自 `fibo.json`；原始进程 CPU 时钟即使为零也保留但不用于比较。数据库吞吐量（Throughput）和平均请求延迟（Average Request Latency）以 Sysbench 完成摘要为准。
- `summarize.py`：只汇总成功完成的实际轮次，按参数分组；小测试单独列出且不计入正式统计；正式均值与样本标准差（Mean and Sample Standard Deviation）使用 `n-1`。失败记录单独列出。参数一致仍需人工检查编译版本和硬件一致。

`longest_sampled_flat_s` 是采样点中 Fibo CPU 计数连续不增长的最大跨度，仅是有限分辨率下的停滞指标；短时间正常等待也可能产生零增量，不能据此直接证明无限饥饿（Unbounded Starvation）。`fibo_overlap_cpu_share` 使用两应用重叠期间累计 CPU 增量除以墙钟跨度。若 Fibo 提前结束，汇总会显式标记，不能将后续时间算作 Fibo 饥饿。

## 验证状态与后续检查

离线检查命令：

```bash
python3 -m unittest discover -v
python3 -m py_compile run_experiment.py sample_cpu.py summarize.py
```

这些只核验参数解析及计数器处理，**不等于复现成功**。完整实验还须验证：两内核实际启动、Fibo 编译、独立 MySQL 初始化、四个小测试阶段贯通、所有正式轮次完成、日志与计算可追溯，以及 CPU 亲和性（CPU Affinity）和两组权重符合设计。提交英文最终报告前，必须使用实际输出更新实验环境、结果、差异分析和限制。
