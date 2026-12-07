"""Build the English v1.0 report from committed analyses and existing figures."""
import json
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'report/EX2_Group16.pdf'
data = json.loads((ROOT / 'results/analysis.json').read_text(encoding='utf-8'))
sweep = json.loads((ROOT / 'results/ule-thread-sweep-20261201-01/sweep-analysis.json').read_text(encoding='utf-8'))
audit = json.loads((ROOT / 'results/primary-audit.json').read_text(encoding='utf-8'))
assert data['formal_run_count'] == 9 and sweep['formal_runs'] == 15 and audit['status'] == sweep['status'] == 'passed'
main = next(x for x in data['comparisons'] if x['parameters']['threads'] == 80)
extension = next(x for x in data['comparisons'] if x['parameters']['threads'] == 40)
cfs = main['schedulers']['cfs']['metrics']
ule = main['schedulers']['ule']['metrics']
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='Body', fontName='Helvetica', fontSize=10, leading=14, spaceAfter=8))
styles.add(ParagraphStyle(name='SmallText', fontName='Helvetica', fontSize=8, leading=11, spaceAfter=6))
styles.add(ParagraphStyle(name='CellText', fontName='Helvetica', fontSize=8, leading=10))
styles['Title'].fontSize = 23
styles['Title'].leading = 28
styles['Title'].alignment = 0
styles['Heading1'].fontSize = 16
styles['Heading1'].leading = 20
styles['Heading1'].textColor = colors.HexColor('#173752')
story = []
WIDTH = A4[0] - 96


def p(text, style='Body'):
    story.append(Paragraph(text, styles[style]))


def heading(text):
    p(text, 'Heading1')


def table(rows, widths=None):
    values = [[Paragraph(escape(str(v)), styles['CellText']) for v in row] for row in rows]
    t = Table(values, colWidths=widths or [WIDTH / len(rows[0])] * len(rows[0]), repeatRows=1, hAlign='LEFT')
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#E8EFF4')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 7), ('RIGHTPADDING', (0, 0), (-1, -1), 7),
        ('TOPPADDING', (0, 0), (-1, -1), 7), ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
        ('LINEBELOW', (0, 0), (-1, 0), .7, colors.HexColor('#A6B7C5')),
        ('LINEBELOW', (0, 1), (-1, -1), .3, colors.HexColor('#DCE3E8')),
    ]))
    story.extend([t, Spacer(1, 10)])


def figure(path, maxheight, caption):
    w, h = ImageReader(str(path)).getSize()
    scale = min(WIDTH / w, maxheight / h)
    story.append(Image(str(path), width=w * scale, height=h * scale))
    p(caption, 'SmallText')


def fmt(m, factor=1, sd='sample_stddev'):
    return '{:.2f} ± {:.2f}'.format(m['mean'] * factor, m[sd] * factor)


def page():
    story.append(PageBreak())


p('A Partial Replication of ULE and CFS Scheduling', 'Title')
p('CS340 Operating Systems · Group 16 · Release v1.0 · 7 December 2026', 'SmallText')
p('Original study: Justinien Bouron et al., <i>The Battle of the Schedulers: FreeBSD ULE vs. Linux CFS</i>, USENIX ATC 2018 [1].')
heading('1. Introduction and claims')
p('Schedulers allocate processor time while balancing responsiveness, fairness and throughput. Comparing whole operating systems would also compare memory, storage and networking subsystems. The original study instead ports FreeBSD ULE into Linux and compares it with Linux CFS in an otherwise shared environment. We reproduce a reduced scope of its single-core experiment and examine how database concurrency changes the observed trade-off.')
table([
    ['Claim', 'Original reference', 'Test and verdict'],
    ['C1: CFS preserves Fibo progress while ULE can strongly deprive it during database competition.', 'Section 5.1; Figure 1', 'Qualitative contrast supported in the adapted configuration. Unbounded starvation remains unproven.'],
    ['C2: Prioritizing the database can improve its throughput and mean latency while reducing Fibo progress.', 'Section 5.1; Table 2 and Figure 1', 'Partially supported: expected database direction in the original local batch, with timing and workload deviations.'],
], [100, 95, WIDTH - 195])
p('The release contains 24 formal runs: nine from the original local batch (CFS 80, ULE 80 and ULE 40 threads, three each), and fifteen from the 1 December concurrency sweep (ULE at 1, 4, 16, 40 and 80 threads, three each). The two batches are analyzed separately. Preparatory trials and the earlier 40-thread experiment that also changed the connection limit are excluded from the reported statistics.')
heading('Principal findings')
p('In the original batch, Fibo received {}% of the contested core under CFS and {}% under ULE during their joint-alive interval. In the December sweep, four client threads left Fibo approximately 35% of the core; the tested 16-, 40- and 80-thread conditions each left it below 1% on average. These results do not establish a universal threshold.'.format(fmt(cfs['fibo_residency_share_in_overlap'],100),fmt(ule['fibo_residency_share_in_overlap'],100)))
p('<b>Overall verdict:</b> partially reproduced in an explicitly adapted virtual environment; the selected scheduling trade-off is supported, while exact original-machine values, unbounded starvation and the paper\'s other experiments remain outside the demonstrated scope.')
p('All uncertainty values are sample standard deviations across three independent executions of a condition, not confidence intervals or significance tests.', 'SmallText')

page(); heading('2. Reproduction setup and deviations')
table([
    ['Component', 'Recorded local configuration'],
    ['Host / guest', 'Intel Core Ultra 5 236V; about 16 GB host RAM; Windows; Ubuntu 18.04.6 x86_64 guest'],
    ['Virtual hardware', 'QEMU/WHPX; Nehalem CPU model; 1 socket, 4 vCPUs, 4096 MiB guest RAM'],
    ['Kernels', '4.9.0-paper02-cfs and 4.9.0-paper02-ule; common normalized configuration'],
    ['Toolchain / database', 'GCC 7.5.0; binutils 2.30; Make 4.1; MySQL 5.7.42; Sysbench 1.0.11'],
    ['Workload', 'Recursive fib(40) repeated 100 times, -O2; oltp_read_write.lua; one 10000-row table; 10000 events; fixed random seed 1'],
    ['Placement / grouping', 'Fibo, MySQL and Sysbench on guest CPU 0; controller on CPU 1; two CPU cgroups with shares=1024; no hard quota'],
    ['Timing / database settings', '7-second Fibo lead; 0.1-second reporting grid; max_connections=112; 128 MB buffer pool; private data directory; Unix socket only'],
], [115, WIDTH-115])
p('Starting code: upstream Linux v4.9 commit <font size="8">69973b830859bc6529a7a0468ba0d80ee5117826</font> and author ULE commit <font size="8">8e76f4826daadebce6e7f5fe9cbd48823fd403a0</font> [2,3]. The source-lock file identifies author-changed blobs. Local source edits affect <i>include/linux/log2.h</i> for CFS and <i>kernel/sched/sched_ktz.c</i> for ULE; exact patches are retained under evidence/logs.')
table([
    ['Item', 'Paper', 'Local setting and reason'],
    ['Machine', '32 AMD Opteron 6172 cores; 32 GB RAM', 'Smaller virtual machine on available hardware; host scheduling and virtual I/O are additional influences.'],
    ['Workload details', 'Fibo + 80-thread database; incomplete implementation and database parameters', 'Explicit reconstructed Fibo, data size and cgroup layout; absolute values are not an exact configuration match.'],
    ['Compatibility', 'Author ULE port on Linux 4.9', 'GCC log2 fix, absent-LLC-domain guard and common RT_GROUP_SCHED; preserve normal topology path.'],
    ['Accounting', 'Cumulative runtime curves', 'Common sched_switch residency reconstruction because ULE process-time accounting was unusable.'],
], [85, 145, WIDTH-230])
p('Full per-condition software versions, boot arguments and kernel configurations are in results/*/environment.json and evidence/kernel-configs/. Historical metadata preserves actual paths; reusable scripts accept their own output locations.', 'SmallText')

page(); heading('3. Measurement and observed scheduling')
p('Scheduled residency sums intervals during which a target task is assigned to CPU 0. It can include interrupt handling and time while the virtual CPU is descheduled by the host; it is not strict user-plus-system process CPU time. Both schedulers use this same trace definition. The recorder tracks thread creation and exit, records raw events and rejects reported trace-buffer losses.')
figure(ROOT/'report/figures/figure_1_residency.png',340,'Figure 1. First formal 80-thread run of each scheduler in the original batch, chosen by run number. The dotted line marks Sysbench launch. Database residency combines MySQL and Sysbench. Source: results/cfs-main/CFS_r01 and results/ule-main/ULE_r01. The horizontal ranges differ because completion times differ.')
p('The group-level overlap measure confirms the contrast in Figure 1. A fixed first-20-second check, while both workloads were alive in all six main runs, gives Fibo shares of 49.28 ± 0.87% under CFS and 1.25 ± 0.66% under ULE. Thus unequal overlap lengths do not explain the qualitative finding. ULE\'s longest sampled flat interval averaged 5.23 ± 0.67 seconds; terminal sub-grid intervals and time after Fibo exit are not interpreted as starvation.')
p('Controlled preparation checks identified three concrete compatibility problems: the upstream GCC link failure was resolved by the log2 correction; the observed ULE boot crash by the absent-domain guard; and cgroup attachment rejection by enabling RT group support in both kernels. These checks justify the implementation adaptations, not a unique explanation for every performance gap from the paper.')
p('Evidence: results/primary-audit.json, per-run trace_metadata.json and trace_cpu_stats.txt; evidence/logs/*patch and retained failure/build logs. All 24 formal runs have successful workload exit codes and recorded zero overruns/dropped events. Gzip integrity and hashes are checked separately; this does not independently reparse every scheduling event.', 'SmallText')

page(); heading('4. Performance and comparison with the paper')
table([
    ['Metric', 'Paper CFS', 'Our CFS', 'Paper ULE', 'Our ULE'],
    ['Transactions/s', '290', fmt(cfs['transactions_per_s']), '532', fmt(ule['transactions_per_s'])],
    ['Mean latency (ms)', '441', fmt(cfs['latency_avg_ms']), '125', fmt(ule['latency_avg_ms'])],
    ['Fibo runtime (s)', '160', 'Not directly comparable', '158', 'Not directly comparable'],
], [100, 65, 115, 65, WIDTH-345])
p('Table 1. Paper values are from Table 2 of [1]. Local values are mean ± sample SD (n=3). Metric units match for database measures, but hardware and reconstructed workload settings differ. Fibo uses different fixed work and residency accounting; its measured wall time is not substituted for the paper\'s runtime.')
gain=(ule['transactions_per_s']['mean']/cfs['transactions_per_s']['mean']-1)*100
reduction=(1-ule['latency_avg_ms']['mean']/cfs['latency_avg_ms']['mean'])*100
p('Within the local original batch, ULE increased whole-run database throughput by {:.2f}% and reduced mean latency by {:.2f}%. Fibo wall completion increased from {} s to {} s. CFS\'s database outlasted Fibo, so its full-run throughput includes a short interval without Fibo competition. This limits an exact steady-state interpretation.'.format(gain,reduction,fmt(cfs['fibo_wall_s']),fmt(ule['fibo_wall_s'])))
rows=[['Metric / scheduler','Absolute gap from paper','Relative gap']]
for metric, sch, ref in [('transactions_per_s','CFS',290),('transactions_per_s','ULE',532),('latency_avg_ms','CFS',441),('latency_avg_ms','ULE',125)]:
    value=(cfs if sch=='CFS' else ule)[metric]['mean'];delta=value-ref
    rows.append([('TPS' if metric=='transactions_per_s' else 'Latency (ms)')+' / '+sch,'{:+.2f}'.format(delta),'{:+.2f}%'.format(delta/ref*100)])
table(rows,[180,170,WIDTH-350])
p('Table 2. Descriptive gaps across different setups, not isolated causal effects. Virtual hardware, smaller fixed work, unknown original database details and host conditions are plausible influences; available checks do not quantify their individual contributions.')
figure(ROOT/'report/figures/figure_2_comparison.png',170,'Figure 2. Original local batch: three runs per condition, means with sample SD bars. The 40-thread group is the fixed-connection-limit extension. It is not pooled with the December sweep.')
p('The original fixed-limit ULE 40-thread extension produced {} transactions/s and {} ms mean latency. Main-batch ignored-error counts averaged 468.67 for CFS and 761.67 for ULE; the corrected 40-thread extension averaged 25.00. All had zero reconnects, but specific SQL error codes were not captured. These are not error-free measurements.'.format(fmt(extension['schedulers']['ule']['metrics']['transactions_per_s']),fmt(extension['schedulers']['ule']['metrics']['latency_avg_ms'])),'SmallText')

page(); heading('5. Latest extension: database concurrency')
p('On 1 December, we tested whether increasing database client concurrency relative to one Fibo worker consistently deprives Fibo of runtime. Only the requested Sysbench thread count changes across 1, 4, 16, 40 and 80; the server connection limit stays at 112. Each condition has three formal runs. Actual block order was 16, 1, 4, 80, 40 after the four-thread condition was prioritized; no measured run was interrupted. The protocol and order change are retained.')
figure(ROOT/'results/ule-thread-sweep-20261201-01/fibo_share_by_threads.png',265,'Figure 3. December ULE sweep. Crosses show individual trials; circles and error bars show mean ± sample SD. The 5% line is a prespecified descriptive severe-deprivation threshold, not a theoretical starvation bound.')
rows=[['Threads','n','Fibo share (%)','First 20 s share (%)','TPS','Mean latency (ms)']]
for g in sweep['groups']:
    m=g['metrics'];rows.append([g['threads'],g['n'],fmt(m['fibo_share_pct'],sd='sd'),fmt(m['first_20_seconds_fibo_share_pct'],sd='sd'),fmt(m['tps'],sd='sd'),fmt(m['latency_ms'],sd='sd')])
table(rows,[45,25,105,115,95,WIDTH-385])
p('Table 3. Each value is mean ± sample SD. All predeclared 5-, 10- and 20-second windows are available in all fifteen runs. The four-thread result does not satisfy the 5% deprivation criterion; all tested 16-, 40- and 80-thread runs do. The limited grid cannot locate an exact threshold, and client concurrency is not the total number of runnable MySQL threads.')
p('Source: results/ule-thread-sweep-20261201-01/{sweep-analysis.json,run-metrics.csv,summary.csv} and threads-N/ULE_r01..03. Each run reports 10000 transactions, zero reconnects and zero recorded trace loss. No trial is omitted.', 'SmallText')

page(); heading('6. Interpretation, limitations and lessons')
p('<b>C1 verdict: supported qualitatively in the adapted configuration.</b> The original matched scheduler comparison and its fixed-window check show a large difference in Fibo progress. The December sweep demonstrates dependence on database concurrency within ULE. Neither establishes unbounded starvation: finite observations cannot prove a task will never run.')
p('<b>C2 verdict: partially supported.</b> The original local comparison follows the paper\'s throughput/latency direction, but exact values are not reproduced under identical original settings. Full-run throughput has a post-Fibo tail in CFS, and ignored SQL errors complicate the amount of internal work per completed transaction. No new CFS batch accompanies the December sweep.')
p('The December 80-thread throughput is much lower than in the original batch despite the same declared workload design. Host thermal/power state and background work were not controlled, and the cohorts were run in blocks. We therefore do not pool the two dates, claim a scheduler regression, or use the old CFS cohort as a matched December control. Within the December sweep, the 16-to-80-thread change also does not show a monotonic Fibo-share trend below 1%.')
table([['Threads','Ignored errors per run (range)'],*[[g['threads'],'{}-{}'.format(int(g['metrics']['ignored_errors']['minimum']),int(g['metrics']['ignored_errors']['maximum']))] for g in sweep['groups']]], [120,WIDTH-120])
p('Table 4. December ignored-error counts. Specific codes were not preserved. The rise at high concurrency is consistent with more contention or retries, but profiling and error-code capture would be required to establish the cause. ULE interactivity classifications were not directly instrumented.')
p('Three repeats per condition describe variation but provide limited statistical power. Host descheduling and interrupts can affect residency and throughput. A trace-buffer loss check does not remove observer overhead. A 0.1-second reporting grid cannot resolve arbitrarily short stalls. Reconstructed Fibo and database settings, the virtual topology patch and grouping choices constrain generalization to the original physical machine.')
p('A useful next controlled test would interleave scheduler conditions on the same host, record power/background state and SQL error codes, and inspect the 4-to-16-client range more densely. These are proposed checks, not completed experiments.')
p('<b>Lessons learned:</b> a zero CPU counter can be an instrumentation failure rather than starvation; successful exit does not imply zero database errors; output directories and run eligibility must distinguish smoke tests, superseded experiments and formal cohorts; and source compatibility changes must remain visible in the report.')
p('<b>Conclusion:</b> the selected single-core scheduling trade-off was partially reproduced, and the latest extension shows severe Fibo deprivation at the tested higher concurrency levels without establishing a universal starvation threshold.')

page(); heading('7. Reproduction record and contributions')
table([
    ['Purpose','Repository entry point'],
    ['Build / boot','README.md; build/build_kernels.sh; scripts/Start-VM.ps1'],
    ['Main experiment / sweep','experiment/run_experiment.py; experiment/run_thread_sweep.sh'],
    ['Recalculate statistics','experiment/analyze_results.py; experiment/analyze_thread_sweep.py'],
    ['Verify retained evidence','scripts/verify_evidence.py; evidence/release-manifest.json'],
    ['Fetch original traces','scripts/fetch_raw_traces.py; v1.0 release ZIP assets'],
    ['Source and modifications','source-lock.json; docs/code-provenance.md; evidence/logs/*patch'],
], [155,WIDTH-155])
p('The repository contains per-run logs, sampled curves, configurations and analysis. Large gzip traces are release attachments, with archive and uncompressed hashes in the evidence manifest, to keep large traces out of Git history. The fetch script restores them under their original relative paths. After restoration, the primary audit can check trace availability; checksummed retention is distinct from independently reconstructing all events.')
p('The clean-machine workflow still depends on obtaining the recorded legacy Ubuntu/MySQL/toolchain versions and initializing a VM. Release-time verification rechecks saved measurements, code tests and packaging; it does not claim a newly completed clean-machine kernel build.')
heading('Contribution statement')
table([
    ['Member / student ID','Documented contribution'],
    ['Zou Xintang / 1240028311','Initial build/experiment package, environment/claim documentation; repository and v1.0 integration with Codex assistance.'],
    ['Kong Xiangyue / 1240027686','VM setup/start/stop and toolchain/configuration records (727f34d, PR #1).'],
    ['Su Peichang / 1240028507','Build/calibration/failure evidence, export/trace utilities and result archive (f9ba31b, 3625501, b43eb95, PR #2).'],
    ['Jiang Yanmao / 1240033328','GitHub nniunniu: submitted earlier report/figure files, configuration records, tools and results in 13 commits through PR #3 on 29 November; PR remains unmerged.'],
], [180,WIDTH-180])
p('This statement describes traceable repository activity, not exclusive authorship of all underlying work. Full names in Chinese and details are in docs/contributions.md. Historical weekly commits and their messages are preserved; the release does not repair missed weekly checks or rewrite older messages.')
p('Attribution correction, 7 December 2026: Zou Xintang confirmed that nniunniu is Jiang Yanmao. PR #3 records the submitted materials; it does not establish sole authorship of their underlying work. The conflicting PR remains unmerged and its older outputs do not replace this release.', 'SmallText')
heading('AI usage statement')
p('Codex assisted source inspection, code and analysis scripts, compatibility diagnosis, automated experiments, figures, writing, verification and packaging. Real runtime logs are retained; test fixtures were not substituted for measurements. Original research and third-party code remain credited to their authors.')

page(); heading('References and evidence map')
p('[1] J. Bouron, S. Chevalley, B. Lepers, W. Zwaenepoel, R. Gouicem, J. Lawall, G. Muller, and J. Sopena. The Battle of the Schedulers: FreeBSD ULE vs. Linux CFS. <i>2018 USENIX Annual Technical Conference</i>, pp. 85-96. <link href="https://www.usenix.org/system/files/conference/atc18/atc18-bouron.pdf">USENIX paper</link>.')
p('[2] Author ULE implementation, JBouron/linux, loadbalancing. Fixed commit 8e76f4826daadebce6e7f5fe9cbd48823fd403a0. <link href="https://github.com/JBouron/linux/tree/8e76f4826daadebce6e7f5fe9cbd48823fd403a0">Pinned source</link>.')
p('[3] Linux kernel v4.9, upstream base commit 69973b830859bc6529a7a0468ba0d80ee5117826. <link href="https://www.kernel.org/pub/linux/kernel/v4.x/linux-4.9.tar.xz">Release archive</link>. License and notices are retained under licenses/.')
p('[4] CS340 Research Paper Replication, academic year 2026-2027. The current Moodle instruction PDF was checked on 7 December 2026 and is byte-identical to the retained local reference. <link href="https://moodle.must.edu.mo/mod/resource/view.php?id=1000138">Course instruction</link>.')
p('[5] Xuan Xie. Final Report Submission Requirements and GitHub Checking. Moodle announcement, 23 November 2026. The final report must be an English PDF named EX2_Group16.pdf, due on 15 December 2026 at 23:59 (Macao time); late submissions are not accepted. The final GitHub check and v1.0 tag were required on 6 December. This release records its actual date and does not claim timely completion of that check. <link href="https://moodle.must.edu.mo/mod/forum/discuss.php?d=54572">Announcement</link>; <link href="https://moodle.must.edu.mo/mod/assign/view.php?id=1023520">assignment deadline</link>.')
table([
    ['Result','Inspect this evidence'],
    ['Tables 1-2 / Figure 1-2','results/analysis.json and results/primary-audit.json; cfs-main, ule-main, ule-extension40-fixedlimit'],
    ['Tables 3-4 / Figure 3','results/ule-thread-sweep-20261201-01/sweep-analysis.json, run-metrics.csv and threads-N'],
    ['Mean / SD calculations','experiment/analyze_results.py and experiment/analyze_thread_sweep.py'],
    ['Trace losses / timings','Each run\'s trace_cpu_stats.txt, trace_metadata.json, cpu_samples.csv and run.json'],
    ['Raw bytes / authenticity limits','evidence/release-manifest.json; scripts/verify_evidence.py; raw trace ZIP assets'],
], [155,WIDTH-155])
p('The source data retain recording dates. The report date identifies the v1.0 packaging update, not a newly executed experiment. The original local batch is from October; the additional sweep is from 1 December. Calibration under Linux 4.15 and superseded connection-limit trials are not pooled into the formal results.')


def footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor('#CBD5DC'))
    canvas.line(48, 42, A4[0]-48, 42)
    canvas.setFont('Helvetica', 8)
    canvas.setFillColor(colors.HexColor('#536571'))
    canvas.drawString(48, 29, 'CS340 | Group 16 | ULE vs. CFS | v1.0')
    canvas.drawRightString(A4[0]-48, 29, str(doc.page))
    canvas.restoreState()


SimpleDocTemplate(str(OUT), pagesize=A4, rightMargin=48, leftMargin=48, topMargin=44,
                  bottomMargin=55, title='CS340 Paper 2 Replication - v1.0', author='CS340 Group 16').build(
    story, onFirstPage=footer, onLaterPages=footer)
print(OUT)
