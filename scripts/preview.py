import json
from pathlib import Path
from PIL import Image,ImageDraw
out=Path('twin/public/data/baseline')
sat=Image.open(out/'satellite.jpg')
sat.thumbnail((375,215))
canvas=Image.new('RGB',(sat.width*2,(sat.height+26)*4),'#142331')
draw=ImageDraw.Draw(canvas)
idx=json.loads((out/'overlays/index.json').read_text())
for i,k in enumerate(['satellite',*idx]):
    panel=sat.convert('RGBA')
    if k in idx:
        overlay=Image.open(out/idx[k]['file']).resize(sat.size)
        panel=Image.alpha_composite(panel,overlay)
    x=i%2*sat.width
    y=i//2*(sat.height+26)
    canvas.paste(panel,(x,y))
    draw.text((x+8,y+sat.height+4),k,fill=idx.get(k,{}).get('color','white'))
canvas.save('docs/qa/screenshots/overlays_preview.png')
