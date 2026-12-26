import sys
from PIL import Image,ImageDraw
import glob,os
out,w,cols=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]);fs=sys.argv[4:]
h=w*16//9;r=-(-len(fs)//cols);im=Image.new('RGB',(cols*(w+6),r*(h+6)),(60,60,60))
for i,f in enumerate(fs):
    a=Image.open(f).resize((w,h),Image.LANCZOS);ImageDraw.Draw(a).text((4,4),os.path.basename(f)[1:6],fill=(255,255,0));im.paste(a,((i%cols)*(w+6),(i//cols)*(h+6)))
im.save(out,quality=92)
