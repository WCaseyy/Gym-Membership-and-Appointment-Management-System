"""Create a small, portable SVG and Markdown table from actual saved medians."""
import json
from pathlib import Path
import sys
from xml.sax.saxutils import escape

root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent.parent/'validation/member-f'
records=[]
folders=[p for p in root.glob('scale-*') if p.is_dir() and p.name.split('-')[1].isdigit()]
for folder in sorted(folders,key=lambda p:int(p.name.split('-')[1])):
    meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'))
    for s in meta['summary']:
        records.append((int(folder.name.split('-')[1]),s))
lines=['| Bookings | Query | Existing median ms | Candidate median ms | Existing / candidate |',
       '| --- | --- | ---: | ---: | ---: |']
for n,s in records:
    lines.append(f"| {n:,} | {s['query']} | {s['existing_median_ms']:.4f} | {s['candidate_median_ms']:.4f} | {s['ratio_existing_over_candidate']:.3f} |")
(root/'performance-summary.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
height=90+len(records)*72
svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" viewBox="0 0 1000 {height}">',
     '<rect width="100%" height="100%" fill="white"/>',
     '<g font-family="Arial, sans-serif" fill="#172b42"><text x="30" y="30" font-size="20">Measured warm-cache query execution time (milliseconds)</text>',
     '<text x="30" y="55" font-size="13">Blue: existing indexes. Orange: extra candidate indexes. Bars share a linear scale within each row.</text>']
for i,(n,s) in enumerate(records):
    y=90+i*72
    values=[s['existing_median_ms'],s['candidate_median_ms']]
    svg.append(f'<text x="30" y="{y+12}" font-size="13">{n:,} / {escape(s["query"])}</text>')
    for j,(v,color) in enumerate(zip(values,['#2463a3','#c77423'])):
        w=490*v/max(values)
        svg.append(f'<rect x="290" y="{y+j*23}" width="{w:.2f}" height="17" fill="{color}"/>')
        svg.append(f'<text x="{300+w:.2f}" y="{y+j*23+13}" font-size="12">{v:.4f} ms</text>')
svg.extend(['</g>','</svg>'])
(root/'performance.svg').write_text('\n'.join(svg),encoding='utf-8')
print('\n'.join(lines))
