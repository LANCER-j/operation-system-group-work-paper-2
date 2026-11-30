"""Plot only measured, validated results in results/analysis.json."""
from pathlib import Path
import sys, json, csv
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'/'python'))
sys.path.insert(0,str(Path(__file__).resolve().parent/'plotting_helpers'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from ssci_style import apply_style, get_palette, save_figure, fig_size, NEUTRAL
apply_style()
data=json.loads((ROOT/'results'/'analysis.json').read_text(encoding='utf-8'))
assert data['formal_run_count']>=6, 'No complete two-kernel comparison available'
main=next(c for c in data['comparisons'] if c['parameters']['threads']==80 and c['at_least_three_runs_each'])
out=ROOT/'report'/'figures';out.mkdir(parents=True,exist_ok=True)
colors=get_palette(3)
fig,axes=plt.subplots(2,1,figsize=fig_size(17,15))
for ax,scheduler,panel in zip(axes,('cfs','ule'),('A','B')):
 runs=sorted((r for r in data['runs'] if r['scheduler']==scheduler and r['condition_id']==main['condition_id']),key=lambda r:r['run'])
 r=runs[0]
 parts=r['run'].replace('\\','/').split('/')[-2:]
 p=ROOT/'results'/parts[0]/parts[1]
 rows=list(csv.DictReader((p/'cpu_samples.csv').open()))
 x=[float(z['elapsed_s']) for z in rows]
 for key,label,color,style,marker in [('fibo_cpu_s','Fibo',colors[0],'-','o'),('database_cpu_s','MySQL + Sysbench',colors[1],'--','s')]:
  ax.plot(x,[float(z[key]) for z in rows],label=label,color=color,linestyle=style,marker=marker,markevery=max(1,len(rows)//12),markersize=3,linewidth=1.4)
 ax.axvline(r['window']['start_elapsed_s'],color=NEUTRAL['axis'],linestyle=':',linewidth=.8)
 ax.set_xlabel('Elapsed Time (s)');ax.set_ylabel('Scheduled Residency (s)')
 ax.set_xlim(left=0);ax.set_ylim(bottom=0)
 ax.text(.015,.96,panel+'  '+scheduler.upper(),transform=ax.transAxes,weight='bold',va='top')
 ax.legend(loc='lower right',frameon=False)
save_figure(fig,'figure_1_residency',output_dir=str(out));plt.close(fig)

conditions=[]
for c in sorted(data['comparisons'],key=lambda q:-q['parameters']['threads']):
 for scheduler in ('cfs','ule'):
  if c['schedulers'][scheduler]['at_least_three_runs']:
   conditions.append((scheduler.upper()+' '+str(c['parameters']['threads']),c['schedulers'][scheduler]))
fig,axes=plt.subplots(1,3,figsize=fig_size(18,7))
specs=[('fibo_residency_share_in_overlap','Fibo Share During Overlap (%)',100),('transactions_per_s','Transactions per Second',1),('latency_avg_ms','Mean Transaction Latency (ms)',1)]
for j,(ax,(metric,label,scale)) in enumerate(zip(axes,specs)):
 for i,(name,group) in enumerate(conditions):
  v=group['metrics'][metric]
  ax.errorbar(i,v['mean']*scale,yerr=v['sample_stddev']*scale,fmt=('o','s','^','D')[i%4],color=colors[i%3],ecolor=NEUTRAL['axis'],capsize=3,markersize=6)
 ax.set_xticks(range(len(conditions)));ax.set_xticklabels([q[0] for q in conditions],rotation=30,ha='right')
 ax.set_xlim(-.5,len(conditions)-.5);ax.set_ylim(bottom=0)
 ax.set_ylabel(label);ax.text(.02,.98,chr(65+j),transform=ax.transAxes,weight='bold',va='top')
save_figure(fig,'figure_2_comparison',output_dir=str(out));plt.close(fig)
(out/'captions.txt').write_text('Figure 1. Cumulative scheduled residency in the first completed trial of each 80-thread condition. The dotted line marks Sysbench launch. Values come from sched_switch traces and can include interrupts and guest descheduling.\n\nFigure 2. Main comparison and thread-count extension. Points are means of three completed runs; error bars are sample standard deviations. Fibo share uses only the joint-alive interval. Labels identify scheduler and Sysbench thread count.\n',encoding='utf-8')
print('Generated figures from '+str(data['formal_run_count'])+' real formal runs.')
