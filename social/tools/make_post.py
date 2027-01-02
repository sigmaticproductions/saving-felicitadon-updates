"""Makes a 1080x1350 post image in the house style.
Usage: python3 make_post.py SCREENSHOT OUT.jpg og|k "Tagline"
(og = Saving Felicitadon, k = Kingdoms; a portrait image is shown whole without the title bar)."""
import json,os
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageEnhance
OUT=''
import glob
def font(n,s):
    for d in ['/usr/share/fonts/truetype/google-fonts/',os.path.join(os.path.dirname(os.path.abspath(__file__)),'fonts/')]:
        if os.path.exists(d+n):return ImageFont.truetype(d+n,s)
    return ImageFont.load_default(s)
W,H=1080,1350
def bg(im):
    w,h=im.size;s=max(W/w,H/h);b=im.resize((int(w*s)+1,int(h*s)+1));b=b.crop(((b.width-W)//2,(b.height-H)//2,(b.width-W)//2+W,(b.height-H)//2+H))
    return ImageEnhance.Brightness(b.filter(ImageFilter.GaussianBlur(28))).enhance(.45)
def make(src,out,game,tag):
    im=Image.open(src).convert('RGB');c=bg(im);d=ImageDraw.Draw(c)
    if im.height>im.width:  # portrait cover: show it whole
        s=H/im.height;fg=im.resize((int(im.width*s),H));c.paste(fg,((W-fg.width)//2,0))
    else:
        top,bot=150,170;bw,bh=W-60,H-top-bot;s=min(bw/im.width,bh/im.height);fg=im.resize((int(im.width*s),int(im.height*s)))
        x=(W-fg.width)//2;y=top+(bh-fg.height)//2
        sh=Image.new('RGBA',(fg.width+40,fg.height+40),(0,0,0,0));ImageDraw.Draw(sh).rounded_rectangle((20,20,fg.width+20,fg.height+20),18,fill=(0,0,0,170));sh=sh.filter(ImageFilter.GaussianBlur(14));c.paste(sh,(x-20,y-12),sh)
        m=Image.new('L',fg.size,0);ImageDraw.Draw(m).rounded_rectangle((0,0,fg.width,fg.height),16,fill=255);c.paste(fg,(x,y),m)
        t1='SAVING FELICITADON' if game=='og' else 'SAVING FELICITADON: KINGDOMS'
        f1=font('Lora-Variable.ttf',64 if game=='og' else 50);f1.set_variation_by_name('Bold')
        tw=d.textlength(t1,font=f1);d.text(((W-tw)/2+3,48+3),t1,font=f1,fill=(40,20,0));d.text(((W-tw)/2,48),t1,font=f1,fill=(240,196,90))
        f2=font('Poppins-Bold.ttf',44);tw=d.textlength(tag,font=f2);d.text(((W-tw)/2,H-bot+38),tag,font=f2,fill=(255,246,220))
        f3=font('Poppins-Medium.ttf',28);s3='Free demo in your browser · sigmatic-productions.itch.io';tw=d.textlength(s3,font=f3);d.text(((W-tw)/2,H-bot+104),s3,font=f3,fill=(201,168,255))
    c.save(OUT+out,quality=90)

if __name__=='__main__':
    import sys;make(sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4] if len(sys.argv)>4 else 'Saving Felicitadon')
