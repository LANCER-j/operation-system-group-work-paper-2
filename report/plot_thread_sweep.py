"""Plot only the completed, audited sweep; individual trials plus mean and SD."""
import argparse
import json
import sys
from pathlib import Path

p=argparse.ArgumentParser()
p.add_argument('root',type=Path)
p.add_argument('--project',type=Path,required=True)
args=p.parse_args()
root,project=args.root.resolve(),args.project.resolve()
sys.path.insert(0,str(project/'report'/'plotting_helpers'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from ssci_style import apply_style,get_palette,save_figure,fig_size,NEUTRAL

data=json.loads((root/'sweep-analysis.json').read_text())
assert data['status']=='passed' and data['formal_runs']==15
apply_style()
colors=get_palette(2)
fig,ax=plt.subplots(figsize=fig_size(17,11))
for i,g in enumerate(data['groups']):
    m=g['metrics']['fibo_share_pct']
    points=[r['fibo_share_pct'] for r in data['runs'] if r['threads']==g['threads']]
    ax.scatter([i-.11,i,i+.11],points,marker='x',color=colors[1],s=28,
               label='Individual Trial' if i==0 else None,zorder=3)
    ax.errorbar(i,m['mean'],yerr=m['sd'],fmt='o',color=colors[0],
                ecolor=NEUTRAL['axis'],capsize=4,markersize=6,
                label='Mean ± Sample SD' if i==0 else None,zorder=4)
ax.axhline(5,color=NEUTRAL['axis'],linestyle=':',linewidth=1,
           label='5% Descriptive Threshold')
ax.set_xticks(range(len(data['groups'])))
ax.set_xticklabels([str(g['threads']) for g in data['groups']])
ax.set_xlabel('Sysbench Threads')
ax.set_ylabel('Fibo Share During Overlap (%)')
ax.set_xlim(-.45,len(data['groups'])-.55)
ax.set_ylim(0,100)
ax.legend(loc='upper right',frameon=False)
save_figure(fig,'fibo_share_by_threads',output_dir=str(root))
plt.close(fig)
(root/'figure-caption.txt').write_text(
    'Figure 1. Fibo scheduled-residency share across five Sysbench concurrency levels under ULE. '
    'Each condition has three formal trials. Crosses are individual trials; circles and error bars '
    'show means and sample standard deviations. Only the interval when Fibo and the database '
    'workload are both alive is included. The dotted 5% line is a descriptive threshold specified '
    'before results, not a theoretical starvation bound. Conditions were run in blocks; host power '
    'and background activity were not controlled. Residency can include interrupts and guest '
    'descheduling. Sources: run-metrics.csv and sweep-analysis.json.\n',encoding='utf-8')
print('Saved validated sweep figure.')
