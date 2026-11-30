from pathlib import Path
import json, sys, statistics, re
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT

ROOT=Path(__file__).resolve().parents[1]
d=json.loads((ROOT/'results'/'analysis.json').read_text(encoding='utf-8'))
main=next(x for x in d['comparisons'] if x['parameters']['threads']==80)
ext=next(x for x in d['comparisons'] if x['parameters']['threads']==40)
assert main['at_least_three_runs_each'] and ext['schedulers']['ule']['n']==3
C=main['schedulers']['cfs']['metrics'];U=main['schedulers']['ule']['metrics'];E=ext['schedulers']['ule']['metrics']
def val(m,k,scale=1,dec=2):
 a=m[k];return f"{a['mean']*scale:.{dec}f} ± {a['sample_stddev']*scale:.{dec}f}"
def mean(m,k):return m[k]['mean']
gain=100*(mean(U,'transactions_per_s')/mean(C,'transactions_per_s')-1)
lat=100*(mean(U,'latency_avg_ms')/mean(C,'latency_avg_ms')-1)
extgain=100*(mean(E,'transactions_per_s')/mean(U,'transactions_per_s')-1)
extlat=100*(mean(E,'latency_avg_ms')/mean(U,'latency_avg_ms')-1)
fwall=100*(mean(U,'fibo_wall_s')/mean(C,'fibo_wall_s')-1)

def ignored_for(scheduler, condition):
 values=[]
 for r in d['runs']:
  if r['scheduler']==scheduler and r['condition_id']==condition['condition_id']:
   parts=r['run'].replace('\\','/').split('/')[-2:]
   raw=(ROOT/'results'/parts[0]/parts[1]/'sysbench_run.log').read_text(encoding='utf-8')
   values.append(int(re.search(r'ignored errors:\s+(\d+)',raw).group(1)))
 return f'{statistics.mean(values):.2f} ± {statistics.stdev(values):.2f}'


doc=Document();s=doc.sections[0]
s.page_width=Cm(21);s.page_height=Cm(29.7)
s.left_margin=s.right_margin=Cm(2)
s.top_margin=s.bottom_margin=Cm(1.7);s.footer_distance=Cm(.8)
for name in ['Normal','Title','Subtitle','Heading 1','Heading 2','Caption']:
 st=doc.styles[name];st.font.name='Calibri';st.font.color.rgb=RGBColor(0,0,0)
 st.font.size=Pt(10.5);st.paragraph_format.space_after=Pt(6);st.paragraph_format.line_spacing=1.10
doc.styles['Title'].font.size=Pt(24)
doc.styles['Subtitle'].font.size=Pt(12)
doc.styles['Heading 1'].font.size=Pt(17)
doc.styles['Heading 2'].font.size=Pt(12)
doc.styles['Heading 2'].paragraph_format.space_before=Pt(8)
doc.styles['Caption'].font.size=Pt(9)
for st in doc.styles:
 for b in list(st.element.iter(qn('w:pBdr'))):b.getparent().remove(b)
foot=s.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.CENTER
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)

def p(t,style=None):
 last=doc.element.body[-2] if len(doc.element.body)>1 else None
 para=doc.add_paragraph(t,style)
 if last is not None and last.tag==qn('w:tbl'):para.paragraph_format.space_before=Pt(6)
 return para
def h(t):doc.add_heading(t,2)
def page(title):doc.add_page_break();doc.add_heading(title,1)
def link(label,url):
 para=doc.add_paragraph();e=OxmlElement('w:hyperlink')
 e.set(qn('r:id'),para.part.relate_to(url,'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',is_external=True))
 r=OxmlElement('w:r');rp=OxmlElement('w:rPr');col=OxmlElement('w:color');col.set(qn('w:val'),'245A81');rp.append(col);r.append(rp)
 t=OxmlElement('w:t');t.text=label;r.append(t);e.append(r);para._p.append(e)
def table(headers,rows,widths):
 t=doc.add_table(rows=1,cols=len(headers));t.autofit=False
 for i,w in enumerate(widths):t.columns[i].width=Cm(w)
 for c,v in zip(t.rows[0].cells,headers):c.text=v
 for row in rows:
  for c,v in zip(t.add_row().cells,row):c.text=str(v)
 for ri,row in enumerate(t.rows):
  pr=row._tr.get_or_add_trPr();pr.append(OxmlElement('w:cantSplit'))
  if ri==0:pr.append(OxmlElement('w:tblHeader'))
  for ci,c in enumerate(row.cells):
   c.width=Cm(widths[ci]);c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
   cp=c._tc.get_or_add_tcPr();bs=OxmlElement('w:tcBorders')
   for side in ['top','bottom','left','right']:
    x=OxmlElement('w:'+side);x.set(qn('w:val'),'single');x.set(qn('w:sz'),'4');x.set(qn('w:color'),'D9D9D9');bs.append(x)
   cp.append(bs);shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'E6EEF4' if ri==0 else ('F6F6F6' if ri%2==0 else 'FFFFFF'));cp.append(shade)
   mar=OxmlElement('w:tcMar')
   for side in ['top','bottom','left','right']:
    x=OxmlElement('w:'+side);x.set(qn('w:w'),'80');x.set(qn('w:type'),'dxa');mar.append(x)
   cp.append(mar)
   for para in c.paragraphs:
    para.paragraph_format.space_after=Pt(1);para.paragraph_format.line_spacing=1.05
    for run in para.runs:run.font.size=Pt(9);run.bold=ri==0
 return t
def figure(filename,caption,width=16.8):
 p('').add_run().add_picture(str(ROOT/'report'/'figures'/filename),width=Cm(width))
 p(caption,'Caption')

doc.add_heading('A Partial Replication of ULE and CFS Scheduling',0)
p('CS340 Operating Systems  |  Section 5.1 and a Thread Count Extension','Subtitle')
p('Experiment date 11 October 2026  |  Nine primary runs with archived preparatory and superseded trials')
h('Overall verdict')
p('The selected scheduling trade-off was partially reproduced in an adapted virtual environment: CFS shared the contested core approximately equally, while ULE strongly favored the database workload and improved its throughput at the expense of Fibo progress. This does not reproduce all experiments in the paper or establish unbounded starvation.')
h('Main findings')
p(f'Across three 80-thread runs per scheduler, Fibo received {100*mean(C,"fibo_residency_share_in_overlap"):.2f}% of the contested core under CFS and {100*mean(U,"fibo_residency_share_in_overlap"):.2f}% under ULE during the joint-alive interval. ULE increased transaction throughput by {gain:.2f}% and reduced mean transaction latency by {abs(lat):.2f}% within this setup. Fibo completion time increased by {fwall:.2f}%.')
table(['Metric','CFS 80 threads','ULE 80 threads'],[
('Fibo residency share during overlap',val(C,'fibo_residency_share_in_overlap',100)+'%',val(U,'fibo_residency_share_in_overlap',100)+'%'),
('Transactions per second',val(C,'transactions_per_s'),val(U,'transactions_per_s')),
('Mean transaction latency in ms',val(C,'latency_avg_ms'),val(U,'latency_avg_ms')),
('Fibo wall-clock completion in s',val(C,'fibo_wall_s'),val(U,'fibo_wall_s')),
('Sysbench ignored errors per run',ignored_for('cfs',main),ignored_for('ule',main))],[7,5,5])
p('All values are mean ± sample standard deviation; n = 3 per condition. Residency is reconstructed from scheduling events, not from ULE’s broken process-time counters. Full database throughput may include a short post-Fibo phase in CFS.','Caption')
h('Scope and claims')
p('Bouron et al. compare ULE, ported from FreeBSD, with Linux’s Completely Fair Scheduler (CFS). Section 5.1 co-schedules Fibo and a database workload on one core. Our targets are the progress/fairness contrast illustrated in Figure 1 and the database performance direction reported in Table 2 [1, printed pp.90–91; PDF pp.7–8].')
p('We built and booted both Linux 4.9 variants, executed three matching main runs each, and added three ULE runs with 40 rather than 80 database threads. Multi-core load balancing, the broader application suite, and Section 5.2 are outside this replication scope.')

page('Experimental setup')
table(['Component','Recorded setup'],[
('Host','Windows build 26300; Intel Core Ultra 5 236V; 8 logical processors; approximately 16 GB RAM'),
('Virtual machine','QEMU 11.1.2; WHPX acceleration; Nehalem CPU model; one socket, four cores; 4096 MiB RAM'),
('Guest system','Ubuntu 18.04.6; one shared disk image for both kernel conditions'),
('Kernel variants','4.9.0-paper02-cfs and 4.9.0-paper02-ule'),
('Compiler and utilities','GCC 7.5.0; GNU binutils 2.30; GNU Make 4.1'),
('Database benchmark','MySQL 5.7.42; Sysbench 1.0.11; oltp_read_write.lua'),
('Placement','Fibo, MySQL and Sysbench on guest CPU 0; controller and sampler on guest CPU 1'),
('CPU grouping','Two groups with cpu.shares = 1024; no hard CPU quota; common RT_GROUP_SCHED support'),
('Fibo','Recursive fib(40), repeated 100 times; identical -O2 build; fixed work rather than a wall-time stop'),
('Database data and budget','One table, 10000 rows; 10000 transaction events; time limit disabled; random seed 1'),
('Database isolation','Fresh private data directory each run; Unix socket only; TCP disabled; 128 MiB buffer pool; max_connections = 112 throughout the primary runs'),
('Timing and repetitions','Fibo starts first; nominal 7 s lead; 0.1 s reporting grid; three runs per condition')],[4.4,12.6])
h('Sources and controlled conditions')
p('The upstream CFS source corresponds to tag v4.9, commit 69973b830859bc6529a7a0468ba0d80ee5117826. The ULE source corresponds to the author’s loadbalancing commit 8e76f4826daadebce6e7f5fe9cbd48823fd403a0. The Linux release archive was checked against the kernel.org SHA256 list; all 20 changed author files were checked against Git blob identifiers before applying the documented compatibility fix.')
p('Both effective kernel configurations match after removing only the LOCALVERSION entry. Identical CPU topology, guest memory, workload parameters and tracing settings were used. ULE does not acquire CFS group-fairness semantics merely because its tasks can enter the same cgroup hierarchy.')
p('Evidence: source-lock.json; evidence/logs/verify-author-files.json; artifacts/*/config.normalized; results/*/environment.json; results/*/build.json. Paths are relative to the project root.','Caption')

page('Adaptations and measurement validation')
table(['Issue observed','Action and evidence','Interpretation'],[
('GCC 7 link failure in upstream 4.9','Undefined ____ilog2_NaN; synchronize the log2.h correction already present in author HEAD. Patch and failed build log retained.','CFS is upstream v4.9 plus a documented compiler compatibility change.'),
('ULE boot NULL dereference','Both generic and Nehalem virtual CPUs crashed in select_task_rq_ktz. Guard absent LLC domains and fall back to rq->sd.','A modified ULE port is tested; cache-domain compatibility is not a claim about unmodified native-machine behavior.'),
('CPU cgroup attachment rejected','With RT_GROUP_SCHED disabled, normal ULE tasks were rejected. Enable it in both kernels; the next smoke test passed.','Common configuration adaptation; ordinary workload priorities remain unchanged.'),
('ULE process time remained zero','A fixed-work probe reported 0 from /proc and the process clock, while sched_switch reconstructed about 0.296 s.','Use validated scheduling traces for both conditions. Never infer starvation from a zero process clock.')],[3.8,7.2,6])
h('What is actually measured')
p('Scheduled residency is the sum of intervals in which the target task is scheduled on CPU 0. It can include interrupt handling and time while the virtual CPU is descheduled by Windows. It therefore differs from strict user-plus-system process CPU time. This distinction applies to all CPU-time comparisons in this report.')
p('The recorder uses a private ftrace instance, a monotonic trace clock, known process IDs, thread snapshots and fork/exit events. It saves raw traces and rejects a run if the ring buffer reports overruns or dropped events. All nine primary runs passed these checks. A separate build-kernel probe yielded 2.445914 s from the normal process clock and 2.446421 s from trace reconstruction, a useful cross-check rather than a universal error bound.')
h('Other deviations from the paper')
p('The paper’s primary machine had 32 AMD cores and 32 GB RAM [1, printed p.89]. Here the CPU, memory, virtualization, measurement method, and compatibility changes differ. The paper does not fully specify the Fibo implementation or the complete database setup, so this workload is a documented reconstruction. The fixed Fibo work is smaller, and in the CFS runs Fibo finishes before the database workload. These differences preclude treating absolute-number gaps as clean replication errors.')

page('Observed scheduling behavior')
figure('figure_1_residency.png','Figure 1. First completed formal trial of each 80-thread condition, selected by run number rather than by outcome. The dotted line marks Sysbench launch. Database residency combines MySQL and Sysbench. Axes report scheduled residency, including the timing limitations described on the previous page.')
p(f'CFS allowed Fibo to keep making progress while the database ran. The mean overlap share was {val(C,"fibo_residency_share_in_overlap",100)}%. Under ULE, the corresponding share was {val(U,"fibo_residency_share_in_overlap",100)}%, and the longest observed zero-growth interval averaged {val(U,"longest_flat_sampled_interval_s")} s. CFS showed no full 0.1 s flat interval in this overlap measure.')
p('These bounded traces support the qualitative fairness trade-off in the adapted setup. They cannot prove that a task would remain starved indefinitely. Completion timestamps include controller polling delay, so sub-grid terminal intervals should not be interpreted as meaningful stalls.')
p('Claim verdict: supported qualitatively for the measured configuration; the stronger claim of unbounded starvation remains untested. Source data: results/cfs-main/CFS_r01 and results/ule-main/ULE_r01, with all three trials included in the summary statistics.')

page('Performance comparison and extension')
figure('figure_2_comparison.png','Figure 2. Means of three completed runs per condition, with sample standard deviation error bars. Labels give scheduler and database thread count. No significance test or confidence interval is implied by these bars.')
h('Main comparison')
p(f'ULE delivered {val(U,"transactions_per_s")} transactions/s versus {val(C,"transactions_per_s")} for CFS, a {gain:.2f}% increase. Mean transaction latency fell from {val(C,"latency_avg_ms")} ms to {val(U,"latency_avg_ms")} ms. However, Fibo took {val(U,"fibo_wall_s")} s to finish under ULE versus {val(C,"fibo_wall_s")} s under CFS. Improved database performance therefore coexisted with slower progress for the competing computation.')
p('Sysbench reported ignored errors despite successful completion of all 10000 reported transactions. Main-run counts were '+ignored_for('cfs',main)+' for CFS and '+ignored_for('ule',main)+' for ULE. All reconnect counts were zero. Specific error codes were not preserved, so these counts must not be described as confirmed deadlocks or as error-free execution.')
h('Thread count extension')
p(f'Only the ULE thread count was reduced from 80 to 40; data size, event budget, Fibo work and other parameters remained fixed. Throughput became {val(E,"transactions_per_s")} transactions/s, an increase of {extgain:.2f}% over ULE with 80 threads. Mean transaction latency became {val(E,"latency_avg_ms")} ms, a reduction of {abs(extlat):.2f}%. Fibo still received only {val(E,"fibo_residency_share_in_overlap",100)}% of the core during overlap.')
p('The final 40-thread cohort reported '+ignored_for('ule',ext)+' ignored errors per run. An earlier three-run extension accidentally reduced the server connection limit from 112 to 72 alongside thread count. Those runs remain archived but are excluded from the primary results; the extension was repeated with max_connections fixed at 112.')
p('This controlled workload change demonstrates sensitivity to concurrency level. It does not establish the exact mechanism of the throughput gain: the lower ignored-error count is consistent with reduced contention or retry overhead, but profiling and error-code capture would be needed to establish a specific mechanism. CFS with 40 threads was not tested, so no cross-scheduler extension conclusion is drawn.')

page('Comparison with published values and limitations')
table(['Metric','Paper CFS','Our CFS','Paper ULE','Our ULE'],[
('Transactions per second','290',val(C,'transactions_per_s'),'532',val(U,'transactions_per_s')),
('Average latency in ms','441',val(C,'latency_avg_ms'),'125',val(U,'latency_avg_ms')),
('Fibo runtime in s','160','Not directly comparable','158','Not directly comparable')],[4.3,2,4.35,2,4.35])
p('Published references are from Table 2 [1, printed p.90]. Our values are mean ± sample standard deviation. The original Fibo runtime is interpreted in the context of the cumulative CPU-time curves, not as the total wall-clock completion time. Our Fibo uses different fixed work and a different timing definition, so no numeric runtime replication error is calculated.','Caption')
h('Size of the descriptive gaps')
p(f'Against the published throughput references, our CFS mean differs by {mean(C,"transactions_per_s")-290:+.2f} transactions/s ({100*(mean(C,"transactions_per_s")/290-1):+.2f}%), and ULE by {mean(U,"transactions_per_s")-532:+.2f} transactions/s ({100*(mean(U,"transactions_per_s")/532-1):+.2f}%). Latency differences are {mean(C,"latency_avg_ms")-441:+.2f} ms for CFS and {mean(U,"latency_avg_ms")-125:+.2f} ms for ULE. These are descriptive gaps across different setups, not isolated effects of the scheduler.')
h('What the evidence explains')
p('Controlled retries establish why three implementation adjustments were necessary: the log2 correction resolved the compiler failure, the domain guard resolved the observed ULE boot crash, and common RT group support resolved cgroup attachment. The thread-count extension demonstrates that benchmark concurrency changes measured performance. None of these checks identifies a unique cause for every gap from the published table.')
audit=json.loads((ROOT/'results'/'primary-audit.json').read_text(encoding='utf-8'))
assert audit['status']=='passed'
a20=audit['datasets'][0]['summary']['fixed_windows']['first_20s']['residency_share']['fibo']
b20=audit['datasets'][1]['summary']['fixed_windows']['first_20s']['residency_share']['fibo']
h('Fixed window robustness check')
p(f'An independent analysis used the same first 20 seconds after Sysbench launch in all six main trials, while both workloads were alive. Fibo received {100*a20["mean"]:.2f}% ± {100*a20["sample_stddev"]:.2f}% under CFS and {100*b20["mean"]:.2f}% ± {100*b20["sample_stddev"]:.2f}% under ULE. Thus the strong scheduling contrast remains when the window length is identical and the post-Fibo database tail is excluded. Evidence: results/primary-audit.json.')
h('Remaining limitations')
p('Three repetitions estimate run-to-run variation but provide limited statistical power. Conditions were run in blocks, not randomized or interleaved. Host power state, thermal behavior and background activity were not fixed. Tracing itself adds overhead. These factors can influence the exact throughput and latency differences.')
p('In CFS, the database outlasted Fibo, so its full-run throughput includes a short phase without the competing computation. Fibo-share calculations exclude that phase, using the interval from Sysbench launch to the earlier observed workload completion. This protects the fairness analysis but does not make the full-run throughput a perfectly matched steady-state contention metric.')
p('Overall verdict: partially reproduced under an explicitly adapted virtual environment. The direction of the scheduling trade-off is supported; exact native-machine numbers and all other paper experiments remain outside the demonstrated result.')

page('Reproduction record and team handoff')
h('Evidence and commands')
p('The project contains original inputs, version identifiers, complete build logs, kernel configurations, compatibility patches, per-run environment and parameter files, Sysbench logs, Fibo checksums, cumulative traces, and machine-readable analysis. Large raw traces are retained as gzip files; results/trace-archive-manifest.json records their original SHA256 hashes and sizes, verified after decompression.')
table(['Purpose','Project location'],[
('Build and boot','build/build_kernels.sh; Start-VM.ps1; Stop-VM.ps1'),
('Run a condition','experiment/run_experiment.py; experiment/README.md'),
('Recalculate statistics','experiment/analyze_results.py; results/analysis.json'),
('Recreate figures','report/plot_results.py; report/figures/'),
('Audit adaptations','evidence/logs/cfs-gcc7-log2.patch; evidence/logs/ule-llc-null.patch'),
('Inspect original failures','vm/serial-ule-first-panic.log; vm/serial-ule-nehalem-panic.log; results/ule-smoke/'),
('Formal cohorts','results/cfs-main/; results/ule-main/; results/ule-extension40-fixedlimit/')],[4.3,12.7])
p('After booting the matching kernel, run the experiment script with --scheduler cfs or --scheduler ule and a new --output directory. Defaults select the 80-thread main experiment; --threads 40 selects the extension. The script rejects the wrong kernel and incomplete timing probes. Summarize only formal runs, and never merge the --smoke outputs into the statistics.')
h('Contribution and AI usage statements')
p('This package was prepared and executed with Codex assistance at the user’s request. AI assistance covered source inspection, experiment and analysis code, compatibility diagnosis, automated execution, figures and this report. Actual runtime logs are preserved; test fixtures were not substituted for measurements. Third-party code and the original paper remain credited to their authors.')
p('Individual student contributions have not been supplied and are not inferred. Before submission, the four team members must review the implementation and findings, add their real names and student IDs, complete an accurate contribution statement, and verify the course disclosure requirements. No remote repository submission or final v1.0 tag has been made.')
h('References')
link('[1] Bouron et al. The Battle of the Schedulers FreeBSD ULE vs Linux CFS. USENIX ATC 2018, pp.85–96.','https://www.usenix.org/system/files/conference/atc18/atc18-bouron.pdf')
link('[2] Author implementation at the pinned loadbalancing commit.','https://github.com/JBouron/linux/tree/8e76f4826daadebce6e7f5fe9cbd48823fd403a0')
link('[3] Linux v4.9 release archive and checksums.','https://www.kernel.org/pub/linux/kernel/v4.x/')
link('[4] QEMU Windows Hypervisor Platform documentation.','https://www.qemu.org/docs/master/system/whpx.html')

doc.core_properties.title='A Partial Replication of ULE and CFS Scheduling'
doc.core_properties.subject='Measured Section 5.1 replication and thread-count extension'
doc.core_properties.author='CS340 replication project'
path=ROOT/'report'/'Paper02_Replication_Report_EN.docx'
doc.save(path)
print(path)
