from pathlib import Path
import numpy as np
from PIL import Image
def layer(path,layer_number):
    data=path.read_bytes()
    start=data.index(b'\0',data.index(b'.cpp',data.index(b'Tile Generator')))+1
    words=np.frombuffer(data,'<u4',0x120000//4,start)
    regs=np.frombuffer(data,'<u4',64,start+0x120000)
    y,x=np.indices((384,496))
    reg=regs[24+layer_number]
    x=(x+(reg&1023))%512
    y=(y+((reg>>16)&511))%512
    pairs=words[(0xf8000+0x2000*layer_number)//4+y//8*32+x//16]
    tile=(pairs>>((1-x//8%2)*16))&65535
    if regs[8] & (1<<(12+layer_number)):
        address=((tile&0x3fff)*2+(tile>>15))*8+y%8
        index=(tile&0x7ff0)|((words[address]>>((7-x%8)*4))&15)
    else:
        address=(tile&0x3fff)*16+y%8*2+x%8//4
        index=(tile&0x7f00)|((words[address]>>((3-x%4)*8))&255)
    color=words[0x40000+index]
    channels=[((color>>i)&31)*255//31 for i in (0,5,10)]
    channels.append(((color&32768)==0)*255)
    return Image.fromarray(np.stack(channels,-1).astype('uint8'),'RGBA')

import argparse
from PIL import ImageDraw, ImageFont, ImageOps, ImageEnhance
from pathlib import Path

def briefing(photo, stadium, title, difficulty, track, rows, accent, out, fonts):
    w,h=1920,1080
    split=1035
    panel=Image.new("RGB",(w,h),(15,21,24))
    draw=ImageDraw.Draw(panel)
    for yy in range(h):
        blend=1-yy/h
        draw.line((0,yy,w,yy),fill=(int(13+13*blend),int(19+15*blend),int(23+15*blend)))
    # Crop away the baked cabinet lettering; the card typesets the same facts at panel resolution.
    photo=photo.convert('RGB').crop((196,9,487,375) if stadium else ((8,9,275,375) if title=='DESERT' else (8,9,311,375)))
    field=ImageOps.fit(photo,(split,h),method=Image.Resampling.LANCZOS)
    field=ImageEnhance.Sharpness(field).enhance(1.22)
    panel.paste(field,(w-split if stadium else 0,0))
    start=(68 if stadium else split+64)
    boundary=w-split if stadium else split
    draw.rectangle((boundary-3,0,boundary+3,h),fill=accent)
    def write(x,y,s,size,color,bold=False):
        font=ImageFont.truetype(str(fonts/('impact.ttf' if bold else 'bahnschrift.ttf')),size)
        draw.text((x,y),s,font=font,fill=color,anchor='lt')
    write(start,82,difficulty.upper(),38,accent)
    write(start,151,title,129,(249,247,239),True)
    write(start,319,track,43,(240,241,234))
    for k,(label,value) in enumerate(rows):
        y=455+k*96
        draw.line((start,y-15,start+733,y-15),fill=(70,77,78),width=2)
        write(start,y,label,26,(154,169,170))
        write(start,y+32,value,36,(242,239,231))
    panel.save(out,format='BMP')

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('states',type=Path)
    ap.add_argument('output',type=Path)
    ap.add_argument('fonts',type=Path)
    args=ap.parse_args();args.output.mkdir(exist_ok=True,parents=True)
    courses=[
      (5,False,'CANYON','Novice','Boulder Canyon Raceway',('11:00','24 °C  /  48%','Tri-oval','High winds','5,000'),(255,166,65)),
      (7,True,'STADIUM','Pro','Tonatiu Stadium',('18:00','35 °C  /  85%','Figure eight','The great bus jump','100,000'),(255,140,65)),
      (9,False,'DESERT','Expert','Twin City 400',('14:00–22:00','35–8 °C  /  19–32%','Desert endurance','100 miles × 4 laps','250,000'),(156,213,79))]
    for slot,stadium,title,difficulty,track,values,accent in courses:
        source=layer(args.states/f'dirtdvls.st{slot}',2)
        labels=['LOCAL TIME','TEMPERATURE / HUMIDITY','COURSE LAYOUT','NOTE','POPULATION' if slot==9 else 'CAPACITY']
        briefing(source,stadium,title,difficulty,track,list(zip(labels,values)),accent,args.output/(title.lower()+'.bmp'),args.fonts)
if __name__=='__main__':
    main()

