> Historical record from PR #3, original date 2026-10-11. This is not the current experiment status. Use the [current README](../../../README.md) and [integration record](../../pr3-integration.md) for v1.0.

# 第 2 篇论文源码审计记录

审计日期：2026-10-11。对象为《The Battle of the Schedulers: FreeBSD ULE vs. Linux CFS》的作者代码。本文属于项目工程记录，不是性能复现报告。

已通过 GitHub 连接工具真实读取相关源码，并比较上游 `v4.9` 和作者 `loadbalancing`。尚未编译、启动或触发任何内核故障。以下行号固定于提交（Commit）`8e76f4826daadebce6e7f5fe9cbd48823fd403a0`，避免后续分支变化影响引用。

## 1. 版本与代码范围

作者内核（Kernel）版本是 Linux 4.9.0；依据根目录 [Makefile 第 1–3 行](https://github.com/JBouron/linux/blob/8e76f4826daadebce6e7f5fe9cbd48823fd403a0/Makefile#L1-L3)。

上游 `v4.9` 的提交为 `69973b830859bc6529a7a0468ba0d80ee5117826`。到作者版本共 66 个提交、20 个差异文件，集中于调度器（Scheduler）、相关头文件、少量编译兼容性修改和性能分析工具 `perf`。根目录 README 没有论文专用实验步骤；差异中没有新增原论文工作负载（Workload）或实验运行脚本。[版本差异](https://github.com/JBouron/linux/compare/69973b830859bc6529a7a0468ba0d80ee5117826...8e76f4826daadebce6e7f5fe9cbd48823fd403a0)

此次搜索没有找到明确配套的独立实验仓库；这个结论只限已检查的公开仓库及搜索结果，不代表证明它从未存在。

## 2. 为什么不能直接用 sysctl 切换

完全公平调度器（Completely Fair Scheduler, CFS）与作者 ULE 调度器（ULE Scheduler）确实同时有源码和编译目标，但“存在开关”不能证明两者在当前版本都能正常运行。

| 已核实事实 | 固定源码位置 |
|---|---|
| 暴露 `kernel.sched_ktz_enabled`，使用普通 `proc_dointvec` 处理整数写入 | [kernel/sysctl.c:283–296](https://github.com/JBouron/linux/blob/8e76f4826daadebce6e7f5fe9cbd48823fd403a0/kernel/sysctl.c#L283-L296) |
| 变量默认值是 1，即默认启用 ULE | [kernel/sched/sched_ktz.c:96](https://github.com/JBouron/linux/blob/8e76f4826daadebce6e7f5fe9cbd48823fd403a0/kernel/sched/sched_ktz.c#L96) |
| `ktz_prio()` 使用该变量，接受优先级 100–139 | [include/linux/sched.h:1998–2010](https://github.com/JBouron/linux/blob/8e76f4826daadebce6e7f5fe9cbd48823fd403a0/include/linux/sched.h#L1998-L2010) |
| 新进程创建时根据开关选择调度类（Scheduling Class） | [kernel/sched/core.c:2415–2418](https://github.com/JBouron/linux/blob/8e76f4826daadebce6e7f5fe9cbd48823fd403a0/kernel/sched/core.c#L2415-L2418) |
| CFS 的 `pick_next_task_fair()` 中有无条件 `BUG()` | [kernel/sched/fair.c:5934](https://github.com/JBouron/linux/blob/8e76f4826daadebce6e7f5fe9cbd48823fd403a0/kernel/sched/fair.c#L5934) |
| CFS 的 `load_balance()` 中也有无条件 `BUG()` | [kernel/sched/fair.c:7701](https://github.com/JBouron/linux/blob/8e76f4826daadebce6e7f5fe9cbd48823fd403a0/kernel/sched/fair.c#L7701) |
| 实时调度类（Real-Time Scheduling Class）后直接接 ULE，跳过 CFS | [kernel/sched/rt.c:2326](https://github.com/JBouron/linux/blob/8e76f4826daadebce6e7f5fe9cbd48823fd403a0/kernel/sched/rt.c#L2326) |
| 原有负载均衡（Load Balancing）的触发调用被注释掉 | [kernel/sched/core.c:3097](https://github.com/JBouron/linux/blob/8e76f4826daadebce6e7f5fe9cbd48823fd403a0/kernel/sched/core.c#L3097) |

据此推断，写入 `0` 会影响后续任务分类，却不会完整恢复上游的 CFS 执行路径；保留的故障断言还可能在相关路径被触发。本文没有执行这个操作，不能声称已经观察到崩溃。

项目采用两套固定源码独立构建：上游 v4.9 提供 CFS，作者固定提交提供 ULE。为减少其他差异，使用相同编译器和配置，并记录所有后续兼容性补丁（Compatibility Patch）。不能把只修改默认开关的作者内核当作合格 CFS 对照。

## 3. 构建核实与限制

ULE 的 `sched_ktz.o` 和运行队列（Run Queue）实现 `runq.o` 被直接编入内核，没有看到专用的 `CONFIG_ULE` 开关。[kernel/sched/Makefile:18–19](https://github.com/JBouron/linux/blob/8e76f4826daadebce6e7f5fe9cbd48823fd403a0/kernel/sched/Makefile#L18-L19)

Linux 4.9 已有 [kernel/configs/kvm_guest.config](https://github.com/JBouron/linux/blob/69973b830859bc6529a7a0468ba0d80ee5117826/kernel/configs/kvm_guest.config)，其中包含虚拟输入输出（Virtual I/O, virtio）设备、PCI、串口等客体配置。[scripts/kconfig/Makefile:114–122](https://github.com/JBouron/linux/blob/69973b830859bc6529a7a0468ba0d80ee5117826/scripts/kconfig/Makefile#L114-L122) 明确提供 `make kvm_guest.config` 对应机制。

版本自带的构建说明列出 GNU C、GNU make、binutils、Perl 5、`bc`，以及特定配置需要的 OpenSSL 等工具。这是旧版本最低要求列表，不代表现代工具链（Toolchain）已经通过验证。[Documentation/Changes:29–103](https://github.com/JBouron/linux/blob/69973b830859bc6529a7a0468ba0d80ee5117826/Documentation/Changes#L29-L103)

作者根目录 Makefile 已含 `-fno-PIE` 选项；不应仅凭旧内核版本猜测需要再添加这个选项。[Makefile:402–407](https://github.com/JBouron/linux/blob/8e76f4826daadebce6e7f5fe9cbd48823fd403a0/Makefile#L402-L407)

当前工程材料只能支撑“已准备固定源码、配置与构建流程”。完成编译、启动和可重复实验后，才可以进一步声称实现了对应阶段的论文复现（Paper Replication）。
