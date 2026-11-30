"""Regenerate the three publication-size report PNGs from saved analysis summaries.

Run from project root:
    python codes/make_report_figures.py --data-dir data --output-dir graph
These exports preserve the scientific results and do not train any model.
"""
from pathlib import Path
import argparse, json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parents[1]

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--data-dir',type=Path,default=ROOT/'data')
parser.add_argument('--output-dir',type=Path,default=ROOT/'graph')
parser.add_argument('--font-dir',type=Path)
args=parser.parse_args()
ASSETS=args.output_dir;ASSETS.mkdir(parents=True,exist_ok=True)
summary=json.loads((args.data_dir/'analysis_summary.json').read_text())
if args.font_dir:
    for p in args.font_dir.glob('*'):
        if p.suffix.lower()in ['.ttf','.otf']:font_manager.fontManager.addfont(str(p))
try:font_manager.findfont('Times New Roman',fallback_to_default=False)
except ValueError as error:
    raise RuntimeError('Install Times New Roman or pass --font-dir; do not silently substitute another report font.')from error
plt.rcParams.update({'font.family':'Times New Roman','font.size':8,'axes.labelsize':8,'xtick.labelsize':8,'ytick.labelsize':8,'legend.fontsize':8,'axes.titlesize':8,'savefig.dpi':400,'axes.spines.top':False,'axes.spines.right':False})
COL=3.386

def savefig(fig,name):
    fig.savefig(ASSETS/name,dpi=400,facecolor='white')
    plt.close(fig)

fig,ax=plt.subplots(figsize=(COL,3.0),layout='constrained')
s=pd.DataFrame(summary['category']).sort_values('success_rate_pct')
ax.barh(s.main_category,s.success_rate_pct,color='#406c8a',height=.68)
for i,r in enumerate(s.itertuples()):ax.text(r.success_rate_pct+1,i,f'{r.success_rate_pct:.1f}%',va='center',fontsize=8)
ax.set(xlim=(0,111),xlabel='Campaigns reaching goal (%)',xticks=[0,25,50,75,100])
ax.grid(axis='x',alpha=.18);ax.set_axisbelow(True)
savefig(fig,'report_01_category.png')

fig,ax=plt.subplots(figsize=(COL,2.25),layout='constrained')
x=np.arange(2);w=.32
rows=summary['duration_comparison']
groups=[(label,[r['success_rate_pct'] for r in rows[start:start+2]],[f"{r['campaigns']:,}" for r in rows[start:start+2]]) for label,start in [('All funding goals',0),('Goals USD 10,000 to under 25,000',2)]]
for i,(label,vals,counts)in enumerate(groups):
    pos=x+(i-.5)*w
    ax.bar(pos,vals,w,label=label,color=['#406c8a','#b56d32'][i])
    for xp,v,n in zip(pos,vals,counts):ax.text(xp,v+1.5,f'{v:.1f}%\nn={n}',ha='center',fontsize=8)
ax.set(ylim=(0,123),yticks=[0,25,50,75,100],ylabel='Campaigns reaching goal (%)',xticks=x,xticklabels=['Up to 14 days','Over 30 to 45 days'])
ax.legend(loc='upper center',bbox_to_anchor=(.5,1.01),frameon=False,ncol=1,fontsize=8)
ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
savefig(fig,'report_02_duration.png')

fig,ax=plt.subplots(figsize=(COL,2.2),layout='constrained')
s=pd.DataFrame(summary['launch_month_year'])
for year,color in zip([2024,2025,2026],['#406c8a','#b56d32','#46805b']):
    t=s.loc[s.launch_year.eq(year)]
    ax.plot(t.launch_month,t.success_rate_pct,marker='o',markersize=2.5,lw=1,label=str(year),color=color)
ax.set(ylim=(0,100),xlim=(.7,12.3),xticks=[1,3,5,7,9,11],xlabel='Launch month (UTC)',ylabel='Campaigns reaching goal (%)')
ax.legend(ncol=3,loc='lower center',frameon=False,handlelength=1)
ax.grid(alpha=.18);ax.set_axisbelow(True)
savefig(fig,'report_03_month.png')

print('Saved three report figures to',ASSETS.resolve())
