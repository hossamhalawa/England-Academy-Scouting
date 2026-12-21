"""Render self-contained scouting snapshots without a browser or network access."""
from datetime import date
from io import BytesIO
from math import cos, sin, tau
from pathlib import Path
from threading import Lock

import reportlab
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

NAVY, BLUE, TEAL = "#122f48", "#245CBB", "#08786F"
MUTED, LINE, PAPER = "#536b7e", "#dfe7ec", "#f2f6f8"
W, H = A4
_LOCK = Lock()
for name, file in (("Scout", "Vera.ttf"), ("ScoutB", "VeraBd.ttf")):
    pdfmetrics.registerFont(TTFont(name, str(Path(reportlab.__file__).parent / "fonts" / file)))


class Sheet:
    def __init__(self, title):
        self.buf = BytesIO()
        self.c = Canvas(self.buf, pagesize=A4, pageCompression=1)
        self.c.setTitle(title)
        self.c.setAuthor("England Academy Scouting")
        self.rect(0, 0, W, 56, NAVY)
        self.rect(32, 20, 4, 17, "#58d2b7")
        self.text(46, 33, "England Academy Scouting", 13, "white", True)
        self.text(W-32, 32, title.upper(), 9, "#ceebe9", True, align="right")
        self.rule(798)
        self.text(32, 818, "Recruitment review   /   " + date.today().strftime("%d %b %Y"), 8, MUTED)
        self.text(W-32, 818, "Recorded data may be incomplete", 8, MUTED, align="right")

    def rect(self, x, y, w, h, color, radius=0):
        self.c.setFillColor(HexColor(color))
        self.c.roundRect(x, H-y-h, w, h, radius, stroke=0, fill=1)

    def rule(self, y):
        self.rect(32, y, W-64, .65, LINE)

    def text(self, x, y, value, size=10, color=NAVY, bold=False, width=530, align="left"):
        s = str(value).replace("\n", " ")
        font = "ScoutB" if bold else "Scout"
        measured = pdfmetrics.stringWidth(s, font, size)
        if measured > width:
            size = max(7, size * width / measured)
            if pdfmetrics.stringWidth(s, font, size) > width:
                while s and pdfmetrics.stringWidth(s+"...", font, size) > width:
                    s = s[:-1]
                s += "..."
        self.c.setFillColor(HexColor("#ffffff" if color == "white" else color))
        self.c.setFont(font, size)
        draw = {"left": self.c.drawString, "right": self.c.drawRightString, "center": self.c.drawCentredString}
        draw[align](x, H-y, s)

    def face(self, person, cx, cy, r):
        self.rect(cx-r, cy-r, r*2, r*2, LINE, r)
        initials = "".join(x[0] for x in person["name"].split()[:2])
        self.text(cx, cy+4, initials, 12, MUTED, True, align="center")
        if not person["photo"]:
            return
        self.c.saveState()
        try:
            pic = ImageReader(person["photo"])
            w,h = pic.getSize()
            scale = 2*r/min(w,h)
            path = self.c.beginPath()
            path.circle(cx, H-cy, r)
            self.c.clipPath(path, stroke=0)
            self.rect(cx-r, cy-r, r*2, r*2, PAPER)
            self.c.drawImage(pic, cx-w*scale/2, H-cy+r-h*scale+0.25*(h*scale-2*r),
                             w*scale, h*scale, mask="auto")
        except (OSError, ValueError):
            pass
        finally:
            self.c.restoreState()

    def radar(self, cx, cy, radius, labels, people):
        def point(i, level):
            a = tau*i/len(labels)
            return cx+level*sin(a), H-cy+level*cos(a)

        def polygon(values, color, fill=False):
            path = self.c.beginPath()
            for i, v in enumerate(values):
                (path.lineTo if i else path.moveTo)(*point(i, radius*v/100))
            path.close()
            self.c.saveState()
            self.c.setStrokeColor(HexColor(color))
            self.c.setLineWidth(1.7 if fill else .65)
            if fill:
                self.c.setFillColor(HexColor(color))
                self.c.setFillAlpha(.09)
            self.c.drawPath(path, stroke=1, fill=int(fill))
            self.c.restoreState()

        for level in [25,50,75,100]:
            polygon([level]*len(labels), LINE)
        for i, label in enumerate(labels):
            self.c.setStrokeColor(HexColor(LINE))
            self.c.line(cx,H-cy,*point(i,radius))
            x,y = point(i,radius+17)
            self.text(x,H-y+3,label,8,MUTED,True,min(100,2*(x-30),2*(W-x-30)), "center")
        for p in people:
            polygon([p["scores"][label] for label in labels],p["color"],True)

    def finish(self):
        self.c.save()
        return self.buf.getvalue()


def _player(p, season, competitions, moves, roles):
    s = Sheet("Player report")
    s.face(p, 68, 115, 36)
    s.text(122, 99, p["name"], 21, NAVY, True, 430)
    s.text(122, 120, p["club"]+"   /   "+p["position"], 11, TEAL, True, 425)
    s.text(122, 141, p["details"], 10, MUTED, width=420)
    s.rect(32,171,W-64,95,NAVY,8)
    s.text(49,193,season[0],10,"#a0e2d6",True,495)
    for i,(label,value) in enumerate(zip(["Minutes","Apps","Starts","Goals","Assists"],season[1:])):
        s.text(49+i*103,217,label,9,"#c9d8e4")
        s.text(49+i*103,249,value,20,"white",True)
    s.text(32,297,"Technical profile",13,NAVY,True)
    labels = list(p["scores"])
    if len(labels)>=3:
        s.radar(171,421,84,labels,[p])
    else:
        s.text(32,338,"Insufficient data for a radar",9,MUTED)
    s.text(329,297,"Role fit",13,NAVY,True)
    for i,(phase,role) in enumerate(roles):
        s.text(329,334+i*57,phase,9,MUTED)
        s.text(329,353+i*57,role,12,TEAL,True,221)
    if not roles:
        s.text(329,332,"No role profile recorded",9,MUTED)
    s.rule(541)
    s.text(32,565,"Competition detail",12,NAVY,True)
    s.text(W-32,565,"Up to four records by minutes",8,MUTED,align="right")
    for i,row in enumerate([("Competition","Min","Apps","Starts","G","A")]+competitions[:4]):
        y = 589+i*18
        s.text(32,y,row[0],9,NAVY,i==0,252)
        for j,v in enumerate(row[1:]):
            s.text(324+j*59,y,v,9,MUTED if not i else NAVY,i==0,50,"right")
    if not competitions:
        s.text(32,611,"No competition figures recorded",9,MUTED)
    s.rule(678)
    s.text(32,702,"Club journey",12,NAVY,True)
    for i,(stamp,route,kind) in enumerate(moves[:3]):
        y=725+19*i
        s.text(32,y,stamp,9,MUTED,width=80)
        s.text(120,y,route,9,NAVY,True,300)
        s.text(W-32,y,kind,9,TEAL,False,130,"right")
    if not moves:
        s.text(32,725,"No club movements recorded",9,MUTED)
    s.text(32,786,"Technical visuals are model estimates. A dash means the figure is unavailable.",8,MUTED)
    return s.finish()


def _comparison(people, phase, role, axes):
    s=Sheet("Comparison report")
    s.text(32,90,role,19,NAVY,True,350)
    s.text(W-32,90,phase,11,TEAL,True,150,"right")
    step=(W-64)/len(people)
    for i,p in enumerate(people):
        x=32+step*i
        s.rect(x+3,109,step-6,3,p["color"])
        s.face(p,x+step/2,145,23)
        for j,v in enumerate((p["name"],p["club"],p["position"],p["age"])):
            s.text(x+step/2,187+j*15,v,10 if not j else 8,p["color"] if not j else MUTED,not j,step-10,"center")
    s.rule(247)
    if len(axes)>=3:
        s.radar(W/2,388,104,axes,people)
    else:
        s.text(W/2,379,"Insufficient shared measures for a radar",11,MUTED,True,align="center")
    if axes:
        s.text(32,546,"Key comparison",13,NAVY,True)
        step=(W-205)/len(people)
        for j,p in enumerate(people):
            s.text(191+j*step,570,p["name"],9,p["color"],True,step-12)
        ordered=sorted(axes,key=lambda a:max(p["scores"][a] for p in people)-min(p["scores"][a] for p in people),reverse=True)
        for i,axis in enumerate(ordered):
            y=594+i*min(28,170/max(1,len(ordered)-1))
            s.text(32,y,axis,9,NAVY,True,145)
            for j,p in enumerate(people):
                x=191+j*step
                s.rect(x,y-7,step-16,7,LINE)
                v=p["scores"][axis]
                if v>0:s.rect(x,y-7,(step-16)*min(1,v/100),7,p["color"])
    s.text(32,786,"Only shared measures are compared. Technical visuals are model estimates.",8,MUTED)
    return s.finish()


def build_pdf(kind, *args):
    with _LOCK:
        return (_player if kind=="player" else _comparison)(*args)

