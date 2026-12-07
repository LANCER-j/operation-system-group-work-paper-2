# CS340 · Paper 2: ULE vs. CFS

论文：Justinien Bouron et al., *The Battle of the Schedulers: FreeBSD ULE vs. Linux CFS*, USENIX ATC 2018, pp. 85–96.

**v1.0 完整材料（2026-12-07）：** 收录英文报告、构建与实验代码、环境与来源说明、24 轮正式实验的逐轮记录和图表，以及可校验的原始跟踪附件。最新实验为 2026-12-01 的 ULE 线程数扩展（1/4/16/40/80 线程，各 3 轮）。原有 9 轮和新增 15 轮分开分析。

发布版本：`v1.0`。已于 2026-12-07 核对 Moodle 最新公告与最终报告入口。报告按要求命名为 `EX2_Group16.pdf`，Moodle 截止时间为 **2026-12-15 23:59（澳门/北京时间）**，每组提交一份英文 PDF，不接受迟交。GitHub 最后检查和 `v1.0` 标签原要求在 **2026-12-06** 完成；本次实际提交与发布时间不回填。GitHub 发布不等于 Moodle 已提交，详见 [要求核对](docs/submission-requirements.md)。

## 报告与结果

2026-12-07 署名更正：已确认 `nniunniu` 为蒋颜懋，贡献说明及发布附件中的报告已更新。此次更正作为后续提交记录；`v1.0` 标签保留首次发布时的提交，实验数据与结论未变。

PR #3 后续合并：已解决五处冲突，保留最新实验、代码及报告的原始内容。旧贯通测试和已替代实验归入 `evidence/history/pr3/`，不计入 24 轮正式实验。报告中的 PR 状态是发布时快照，最新合并状态与逐文件处理见 [合并记录](docs/pr3-integration.md)。

- [英文报告 PDF](report/EX2_Group16.pdf)：论文结论、环境偏差、论文与本组对照、均值与样本标准差、扩展、局限和贡献。
- [v1.0 发布页及原始跟踪附件](https://github.com/LANCER-j/operation-system-group-work-paper-2/releases/tag/v1.0)。大体积跟踪不进入 Git 历史；下载与校验命令见下文。
- [课程要求核对记录](docs/submission-requirements.md)、[成员贡献和 AI 使用](docs/contributions.md)。

聚焦原论文第 5.1 节、Figure 1 和 Table 2，比较同一 Linux 4.9 基础上的 CFS 与作者移植的 ULE。总体判定为**部分复现**：支持适配环境中的调度取舍，未证明无限饥饿，也未复现论文的全部实验或原机器绝对数值。

| 原有 80 线程对照（n=3，均值 ± 样本标准差） | CFS | ULE |
|---|---:|---:|
| Fibo 共同存活区间驻留份额 | 49.11 ± 0.94% | 1.63 ± 0.75% |
| 数据库吞吐量（transactions/s） | 343.98 ± 6.07 | 470.82 ± 6.83 |
| 平均事务延迟（ms） | 232.27 ± 4.04 | 169.36 ± 2.63 |

最新 ULE 扩展中，1/4/16/40/80 线程的 Fibo 驻留份额均值依次为 82.39%、35.04%、0.89%、0.42%、0.65%。每组 3 轮；完整标准差、固定时间窗与逐轮数值见 [最新扩展](results/ule-thread-sweep-20261201-01/summary.csv)。16/40/80 线程条件均出现强烈抑制，不能据此推导普适阈值。两批宿主状态未受控，12 月没有同期 CFS 对照，禁止跨批合并或作调度器因果比较。数据库存在忽略错误；详细边界见报告和 [claims.md](docs/claims.md)。

## 目录

| 路径 | 用途 |
|---|---|
| `report/` | 英文 PDF、生成脚本、主实验图表及绘图脚本 |
| `results/analysis.json`、`primary-audit.json` | 原有 9 轮正式实验的统计与审计 |
| `results/cfs-main`、`ule-main`、`ule-extension40-fixedlimit` | 原有 3 个条件的逐轮记录，各 3 轮 |
| `results/ule-thread-sweep-20261201-01/` | 最新 5 个线程条件、15 轮数据、协议、分析与图表 |
| `evidence/` | 构建日志、兼容补丁、内核配置、校验清单 |
| `build/`、`experiment/` | 固定源码构建、负载、采样、审计及分析入口 |
| `scripts/` | 参数化虚拟机入口、证据下载和校验 |
| `docs/`、`source-lock.json`、`licenses/` | 环境、验证方案、来源、固定提交与许可证 |
| `calibration/`、`vm/`、`results-json.zip` | 历史校准、失败及早期汇总；不替代当前正式分析 |

根目录旧版 `Start-VM.ps1`、`Stop-VM.ps1`、`create_seed.py` 保留成员工作记录；其中含原机器的目录或设备设置。新环境使用 `scripts/Start-VM.ps1` 的显式参数入口。

## 准备环境

先按 [环境说明](docs/environment.md) 准备独立 Ubuntu 18.04.6 x86_64 虚拟机、GCC 7、MySQL 5.7 和 Sysbench 1.0。将本仓库复制到该虚拟机中无空格的路径。构建和实验脚本在 Linux 客户机运行；不要在 Windows PowerShell 中运行 Linux 命令。

仓库未提供虚拟机磁盘、内核二进制或数据库数据文件。使用普通容器不能替换宿主内核，因此不作为两内核对照的启动方式。新机器完整复现仍需按此流程验证；仅通过离线测试不等于性能实验成功。

## 构建与启动

以下命令均从仓库根目录执行，除非明确说明。

```bash
# 在 Linux 构建虚拟机内；脚本自动下载固定提交源码
bash build/build_kernels.sh configure
JOBS=2 bash build/build_kernels.sh all

# 仅在实验虚拟机内生成启动所需的 initramfs
sudo bash build/make_initramfs_in_guest.sh cfs build/work/artifacts/cfs
sudo bash build/make_initramfs_in_guest.sh ule build/work/artifacts/ule
```

输出位于 `build/work/`：工具版本、源码标识、配置差异、补丁及构建日志在 `logs/`；内核、模块包和配置在 `artifacts/cfs/` 与 `artifacts/ule/`。构建脚本不安装宿主内核；initramfs 脚本会写入实验客户机的 `/boot` 和 `/lib/modules`，但不修改引导器。

Windows/QEMU 启动：先将两套产物复制到 Windows 可访问目录，使用已初始化、可以登录的客户机磁盘。在客户机内用 `lsblk -f` / `blkid` 确认根分区 UUID；不能照搬其他机器的分区标识。

```powershell
# 示例路径需替换为实际值；QEMU 和客户机磁盘需提前准备
./scripts/Start-VM.ps1 -Variant cfs `
  -QemuPath 'D:/qemu/qemu-system-x86_64.exe' `
  -DiskPath 'D:/paper02/guest.qcow2' `
  -ArtifactDirectory 'D:/paper02/artifacts/cfs' `
  -RootDevice 'UUID=<实际根分区UUID>'
```

ULE 使用相同虚拟硬件设置与用户空间，选择 `-Variant ule` 和对应产物目录。一次只运行一个实验客户机，关闭后再切换；不要让两个进程同时写同一磁盘。启动后核验 `uname -r`、`cat /proc/cmdline`、`lscpu`；ULE 的 `/proc/sys/kernel/sched_ktz_enabled` 应为 `1`，CFS 不应有该文件。不要将作者分支的 ULE 开关改成 `0` 来代替独立 CFS 内核。

## 实验入口

先在相应内核下执行小规模贯通测试（smoke test）。绝对输出路径可避免包装脚本切换目录引起歧义。

```bash
sudo python3 experiment/run_experiment.py --scheduler cfs --smoke \
  --output "$PWD/results/cfs-smoke"
# 切换到 ULE 内核后，将 scheduler 与输出目录同时改为 ule
```

重新执行正式实验时，每个条件可运行 3 轮；输出目录必须是新的，脚本拒绝覆盖。

```bash
# CFS 内核
sudo python3 experiment/run_experiment.py --scheduler cfs \
  --output "$PWD/results/cfs-main" --runs 3
# ULE 内核
sudo python3 experiment/run_experiment.py --scheduler ule \
  --output "$PWD/results/ule-main" --runs 3
```

每轮产生 `run.json`、`fibo.json`、`sysbench_run.log`、`cpu_samples.csv` 和跟踪元数据；每组保留环境、参数、编译信息与计时探针。v1.0 已附这些逐轮输出。

在 ULE 内核执行新的五条件扩展（按 16、1、4、80、40 顺序，每组 3 轮，固定连接上限 112）：

```bash
bash experiment/run_thread_sweep.sh "$PWD/results/new-ule-sweep"
```

## 复算与原始跟踪

以下离线操作不要求启动实验内核。分析脚本只依赖 Python 标准库。统计输出使用新路径，以免覆盖留存证据。

```bash
python3 scripts/verify_evidence.py
python3 scripts/fetch_raw_traces.py
python3 scripts/verify_evidence.py --include-raw
mkdir -p local/recheck
python3 experiment/analyze_results.py results/cfs-main results/ule-main \
  results/ule-extension40-fixedlimit --output local/recheck/analysis.json
python3 experiment/audit_primary.py results/cfs-main results/ule-main \
  results/ule-extension40-fixedlimit > local/recheck/audit.json
# 线程扩展分析会重写指定目录的汇总；先复制到独立目录
cp -a results/ule-thread-sweep-20261201-01 local/recheck/sweep
python3 experiment/analyze_thread_sweep.py local/recheck/sweep --project .
```

首次下载四个 ZIP 附件并核验 SHA256 后，脚本将 32 个 gzip 跟踪（24 轮正式实验及各条件的前置计时探针）恢复到原相对路径。仅校验 Git 内证据不需要下载；完整主批次审计要求跟踪存在。校验哈希和 gzip 完整性不等于重新解析每条调度事件。

报告可用已提交的统计和图片重新生成：

```bash
python3 -m pip install -r report/requirements.txt
python3 report/build_final_report.py
```

如需重绘图表，在独立的现代 Python 环境安装 `report/plot-requirements.txt`，运行 `python3 report/plot_results.py` 和 `python3 report/plot_thread_sweep.py results/ule-thread-sweep-20261201-01 --project .`。这些版本来自原绘图环境，不是 Ubuntu 18.04 客户机的依赖；重绘可能改变文件字节，不应覆盖需要按原清单校验的发布副本。

时间预算：首次两内核构建建议预留数小时（规划值，随硬件变化）；贯通测试通常应先预留数分钟，但数据库初始化也有成本。正式单轮执行超时默认 1800 秒，初始化各阶段默认 600 秒，这些是保护上限而非预计性能；实际耗时以对应实验日志为准。

## 本地检查

```bash
python3 -m unittest discover -s experiment -p 'test_*.py' -v
python3 experiment/analyze_results.py --self-test
bash -n build/build_kernels.sh
bash -n build/make_initramfs_in_guest.sh
bash -n experiment/run_experiment.sh
```



## 提交约定

每条新提交说明包含真实学号、全名和变更内容。历史提交及成员合并记录保持原样；v1.0 不补写或重写过去的周提交。贡献见 [docs/contributions.md](docs/contributions.md)。

`.gitignore` 排除内核二进制、磁盘镜像、缓存、密钥和原始大体积跟踪；小型逐轮数据和图表随 Git 提交。不要上传整个本地 submission ZIP。

原文：[USENIX PDF](https://www.usenix.org/system/files/conference/atc18/atc18-bouron.pdf)。作者代码：[JBouron/linux — loadbalancing](https://github.com/JBouron/linux/tree/loadbalancing)。代码来源、改动与 AI 使用见 [来源说明](docs/code-provenance.md)。
