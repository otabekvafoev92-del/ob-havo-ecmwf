"""22.12.2026: the Osmon seal v2 (guilloche band, gold rings, text on the ring) and the corner badge for videos and photos — drafts for the owner's choice."""
import cairocffi as cairo, math
NAVY=(0.078,0.137,0.227); AMBER=(0.96,0.56,0.13); GOLD=(0.83,0.66,0.33); BLUE=(0.27,0.52,0.93)
import os
BR=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'brand')
MARK=cairo.ImageSurface.create_from_png(os.path.join(BR, 'mark.png'))
def font(c,s,w=cairo.FONT_WEIGHT_BOLD,f='Inter'): c.select_font_face(f,cairo.FONT_SLANT_NORMAL,w); c.set_font_size(s)
def arc_text(c,txt,cx,cy,r,mid,inside=False,spacing=1.0):
    # letters along a circle, centred on angle mid (radians, 0 = right, clockwise); top text reads left→right, bottom text upright
    ws=[c.text_extents(ch)[4]*spacing for ch in txt]; tot=sum(ws); ang=tot/r
    a=mid-ang/2 if not inside else mid+ang/2
    for ch,w in zip(txt,ws):
        da=w/r; am=a+da/2 if not inside else a-da/2
        c.save(); c.translate(cx+r*math.cos(am),cy+r*math.sin(am)); c.rotate(am+math.pi/2 if not inside else am-math.pi/2)
        e=c.text_extents(ch); c.move_to(-e[4]/2,0); c.show_text(ch); c.restore()
        a=a+da if not inside else a-da
def paint_mark(c,cx,cy,size,alpha=1):
    k=size/MARK.get_width(); c.save(); c.translate(cx-size/2,cy-size/2); c.scale(k,k); c.set_source_surface(MARK,0,0); c.get_source().set_filter(cairo.FILTER_BEST); c.paint_with_alpha(alpha); c.restore()
def seal(path,S=1200,dark=False,lang_top='OSMON · OB-HAVO',bottom='ECMWF IFS · TOSHKENT'):
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,S,S); c=cairo.Context(s); cx=cy=S/2; R=S*0.47
    ink=(1,1,1) if dark else NAVY; bg=NAVY if dark else (1,1,1)
    # body with soft shadow
    for i in range(14,0,-1): c.set_source_rgba(0,0,0,0.012); c.arc(cx,cy+S*0.012,R+i*S*0.002,0,2*math.pi); c.fill()
    g=cairo.RadialGradient(cx-R*0.3,cy-R*0.35,R*0.1,cx,cy,R)
    if dark: g.add_color_stop_rgb(0,0.13,0.21,0.34); g.add_color_stop_rgb(1,0.05,0.09,0.16)
    else: g.add_color_stop_rgb(0,1,1,1); g.add_color_stop_rgb(1,0.95,0.96,0.98)
    c.set_source(g); c.arc(cx,cy,R,0,2*math.pi); c.fill()
    # outer rings: gold double line
    for rr,lw in ((R*0.985,S*0.012),(R*0.93,S*0.0035)): c.set_source_rgb(*GOLD); c.set_line_width(lw); c.arc(cx,cy,rr,0,2*math.pi); c.stroke()
    # guilloche band: fine rosette lines between the rings
    c.save(); c.arc(cx,cy,R*0.92,0,2*math.pi); c.arc_negative(cx,cy,R*0.66,2*math.pi,0); c.clip()
    c.set_line_width(S*0.0009)
    for j in range(36):
        c.set_source_rgba(*(GOLD if j%2 else ink),0.18 if not dark else 0.22)
        ph=j*2*math.pi/36
        for t in range(0,721):
            a=t/720*2*math.pi; r_=R*0.79+R*0.11*math.sin(9*a+ph)
            (c.move_to if t==0 else c.line_to)(cx+r_*math.cos(a),cy+r_*math.sin(a))
        c.stroke()
    c.restore()
    # text ring
    c.set_source_rgb(*ink); font(c,S*0.072); arc_text(c,lang_top,cx,cy,R*0.745,-math.pi/2,spacing=1.06)
    font(c,S*0.046,cairo.FONT_WEIGHT_BOLD); c.set_source_rgb(*ink); arc_text(c,bottom,cx,cy,R*0.80,math.pi/2,inside=True,spacing=1.12)
    # stars at 9 and 3 o'clock
    for a in (math.pi,0):
        x=cx+R*0.79*math.cos(a); y=cy+R*0.79*math.sin(a); c.set_source_rgb(*AMBER); c.save(); c.translate(x,y)
        for k in range(10):
            rr=S*0.022 if k%2==0 else S*0.009; aa=k*math.pi/5-math.pi/2; (c.move_to if k==0 else c.line_to)(rr*math.cos(aa),rr*math.sin(aa))
        c.close_path(); c.fill(); c.restore()
    # inner disc
    c.set_source_rgb(*GOLD); c.set_line_width(S*0.005); c.arc(cx,cy,R*0.62,0,2*math.pi); c.stroke()
    c.set_source_rgba(*((0.04,0.08,0.15) if dark else (1,1,1)),1); c.arc(cx,cy,R*0.6,0,2*math.pi); c.fill()
    paint_mark(c,cx,cy-R*0.12,R*0.6)
    font(c,S*0.06); c.set_source_rgb(*ink); t='osmon'; e=c.text_extents(t); c.move_to(cx-e[4]/2,cy+R*0.33); c.show_text(t)
    font(c,S*0.022,cairo.FONT_WEIGHT_NORMAL); c.set_source_rgba(*ink,0.75); t='@osmon_obhavo · EST. 2026'; e=c.text_extents(t); c.move_to(cx-e[4]/2,cy+R*0.43); c.show_text(t)
    s.write_to_png(path)
def badge(path,dark=True):
    # the photo/video corner badge: mark + wordmark + thin divider + source line
    W,H=1400,360; s=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H); c=cairo.Context(s)
    def rr(x,y,w,h,r): c.new_sub_path(); c.arc(x+w-r,y+r,r,-math.pi/2,0); c.arc(x+w-r,y+h-r,r,0,math.pi/2); c.arc(x+r,y+h-r,r,math.pi/2,math.pi); c.arc(x+r,y+r,r,math.pi,1.5*math.pi); c.close_path()
    c.set_source_rgba(*(NAVY if dark else (1,1,1)),0.94); rr(10,10,W-20,H-20,H/2-10); c.fill()
    c.set_source_rgb(*GOLD); c.set_line_width(5); rr(22,22,W-44,H-44,H/2-22); c.stroke()
    paint_mark(c,H/2+4,H/2,H*0.62)
    ink=(1,1,1) if dark else NAVY
    font(c,118); c.set_source_rgb(*ink); c.move_to(H-10,H/2+40); c.show_text('osmon')
    x=H-10+c.text_extents('osmon')[4]+40; c.set_source_rgba(*GOLD,0.9); c.rectangle(x,H*0.28,4,H*0.44); c.fill()
    font(c,46); c.set_source_rgb(*AMBER); c.move_to(x+34,H/2-8); c.show_text('OB-HAVO')
    font(c,34,cairo.FONT_WEIGHT_NORMAL); c.set_source_rgba(*ink,0.8); c.move_to(x+34,H/2+46); c.show_text('ECMWF · @osmon_obhavo')
    s.write_to_png(path)
if __name__ == '__main__':
    o=os.path.join(BR,'v2'); os.makedirs(o,exist_ok=True)
    seal(os.path.join(o,'seal_light.png')); seal(os.path.join(o,'seal_dark.png'),dark=True); badge(os.path.join(o,'badge_dark.png')); badge(os.path.join(o,'badge_light.png'),dark=False)
