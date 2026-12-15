"""Pauta de percussão em duas vozes a partir da grade quantizada, sem detector."""
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

DUR = {16: "whole", 8: "half", 4: "quarter", 2: "eighth", 1: "16th"}
MAPPING = {"bumbo": ("F",4,.5,36), "caixa": ("C",5,2.5,38), "chimbal": ("G",5,4.5,42),
           "aberto": ("G",5,4.5,46), "pedal": ("D",4,-.5,44), "chimbal_incerto": ("G",5,4.5,42),
           "ride": ("F",5,4.,51), "sino": ("F",5,4.,53), "crash": ("A",5,5.,49)}
HEADS={"chimbal":"x","aberto":"circle-x","pedal":"x","chimbal_incerto":"x","ride":"x","sino":"diamond","crash":"x"}
LABELS={"chimbal":"Chimbal fechado","aberto":"Chimbal aberto","pedal":"Chimbal de pedal",
        "chimbal_incerto":"Chimbal sem articulação confirmada","ride":"Ride","sino":"Sino do ride","crash":"Crash"}
def xml_id(p):
    return "P1-IAmbiguo" if p=="chimbal_incerto" else f"P1-I{MAPPING[p][3]}"



@dataclass
class Token:
    pos: int
    dur: int
    notes: tuple = ()
    beams: dict = field(default_factory=dict)


def split_voice(source):
    if not source:
        return [Token(0, 16)]
    out = []
    pos = 0
    while pos < 16:
        rest = pos not in source
        next_hit = next((n for n in range(pos+1,16) if n in source), 16)
        dur = next(d for d in (8,4,2,1) if (d <= 4 or rest) and pos % d == 0 and d <= next_hit-pos)
        out.append(Token(pos, dur, source.get(pos, ())))
        pos += dur
    for beat in range(4):
        # Une colcheias/semicolcheias do mesmo pulso, mas nunca atravessa pausas.
        group = []
        def finish():
            if len(group) < 2:
                return
            for i,t in enumerate(group):
                t.beams[1] = "begin" if i == 0 else "end" if i == len(group)-1 else "continue"
                if t.dur == 1:
                    before = i > 0 and group[i-1].dur == 1
                    after = i+1 < len(group) and group[i+1].dur == 1
                    t.beams[2] = ("continue" if before and after else "end" if before
                                  else "begin" if after else "backward hook" if i == len(group)-1
                                  else "forward hook")
        for t in [t for t in out if t.pos//4 == beat]:
            if t.notes and t.dur < 4:
                group.append(t)
            else:
                finish()
                group.clear()
        finish()
    return out


def voices(hits, bars):
    parts = defaultdict(list)
    for h in hits:
        parts[(h.step//16, 2 if h.piece=="bumbo" else 1, h.step%16)].append(h.piece)
    sheet = []
    for bar in range(bars):
        upper, lower = ({s:tuple(parts[(bar,v,s)]) for s in range(16) if (bar,v,s) in parts}
                        for v in (1,2))
        # Não sobrecarrega compassos de uma só voz com pausas da outra.
        layout = {1:split_voice(upper)} if upper or not lower else {}
        if lower:
            layout[2] = split_voice(lower)
        sheet.append(layout)
    return sheet


def elem(node, tag, value=None, **attributes):
    n = ET.SubElement(node,tag,attributes)
    if value is not None: n.text = str(value)
    return n


def xml_bytes(hits, bpm, bars, title, first_bar=0):
    root = ET.Element("score-partwise", version="4.0")
    elem(root, "movement-title", title)
    sp = elem(elem(root,"part-list"),"score-part",id="P1")
    elem(sp, "part-name", "Bateria")
    used={h.piece for h in hits}
    for name, (_, _, _, midi) in MAPPING.items():
        if name not in used:continue
        elem(elem(sp,"score-instrument",id=xml_id(name)),"instrument-name",LABELS.get(name,name.title()))
    for name, (_, _, _, midi) in MAPPING.items():
        if name not in used:continue
        mi = elem(sp,"midi-instrument",id=xml_id(name))
        elem(mi,"midi-channel",10)
        elem(mi,"midi-unpitched",midi+1)
    part = elem(root,"part",id="P1")
    for b, bar in enumerate(voices(hits,bars)):
        m = elem(part,"measure",number=str(first_bar+b+1))
        if b and b%2==0:
            elem(m,"print",**{"new-system":"yes"})
        if not b:
            a = elem(m,"attributes")
            elem(a,"divisions",4)
            t = elem(a,"time"); elem(t,"beats",4); elem(t,"beat-type",4)
            elem(elem(a,"clef"),"sign","percussion")
            direction = elem(m,"direction",placement="above")
            metro = elem(elem(direction,"direction-type"),"metronome")
            elem(metro,"beat-unit","quarter")
            elem(metro,"per-minute",f"{float(bpm):g}")
            elem(direction,"sound",tempo=f"{float(bpm):g}")
        for index,(v,tokens) in enumerate(bar.items()):
            if index: elem(elem(m,"backup"),"duration",16)
            for t in tokens:
                for i,p in enumerate(t.notes or ("",)):
                    n = elem(m,"note")
                    if i: elem(n,"chord")
                    if p:
                        step, octave, _, gm = MAPPING[p]
                        u = elem(n,"unpitched")
                        elem(u,"display-step",step); elem(u,"display-octave",octave)
                    else:
                        r = elem(n,"rest",**({"measure":"yes"} if t.dur==16 else {}))
                        if len(bar)==2:
                            elem(r,"display-step","F" if v==1 else "E")
                            elem(r,"display-octave",5 if v==1 else 4)
                    elem(n,"duration",t.dur)
                    if p: elem(n,"instrument",id=xml_id(p))
                    elem(n,"voice",v)
                    elem(n,"type",DUR[t.dur])
                    if p:
                        elem(n,"stem","up" if v==1 else "down")
                        if p in HEADS: elem(n,"notehead",HEADS[p],**({"parentheses":"yes"} if p=="chimbal_incerto" else {}))
                    if not i:
                        for level, label in t.beams.items():
                            elem(n,"beam",label,number=str(level))
        if b==bars-1:
            elem(elem(m,"barline",location="right"),"bar-style","light-heavy")
    ET.indent(root)
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)


def pdf(path, hits, bpm, bars, title):
    import reportlab
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont as RLFont
    from reportlab.pdfgen.canvas import Canvas
    from fontTools.ttLib import TTFont
    from fontTools.pens.basePen import BasePen
    from fontTools.pens.boundsPen import BoundsPen

    rlf = Path(reportlab.__file__).parent / "fonts"
    pdfmetrics.registerFont(RLFont("VeraText",str(rlf/"Vera.ttf")))
    pdfmetrics.registerFont(RLFont("VeraTitle",str(rlf/"VeraBd.ttf")))
    source = TTFont(Path(__file__).parent/"fontes"/"NotoMusic-Regular.ttf")
    glyphs = source.getGlyphSet(); cmap = source.getBestCmap()
    w,h = A4
    c = Canvas(str(path),pagesize=A4)
    c.setTitle(title+" | Partitura de bateria")
    c.setSubject("Partitura convencional em duas vozes, bateria em compasso 4/4")
    c.setLineCap(0)
    units = 7.4

    class DrawPen(BasePen):
        def __init__(self, path):
            super().__init__(glyphs); self.path=path
        def _moveTo(self,p): self.path.moveTo(*p)
        def _lineTo(self,p): self.path.lineTo(*p)
        def _curveToOne(self,a,b,d): self.path.curveTo(*a,*b,*d)
        def _closePath(self): self.path.close()
        def _endPath(self): pass

    def glyph(cp,x,y,pt):
        g=glyphs[cmap[cp]]
        bounds=BoundsPen(glyphs);g.draw(bounds)
        a,b,d,e=bounds.bounds
        c.saveState()
        c.translate(x,y)
        scale=pt/(e-b)
        c.scale(scale,scale)
        c.translate(-(a+d)/2,-(b+e)/2)
        path=c.beginPath();g.draw(DrawPen(path));c.drawPath(path,stroke=0,fill=1)
        c.restoreState()

    def head(piece,x,y):
        if piece in HEADS:
            if piece=="sino":
                p=c.beginPath();p.moveTo(x-3.4,y);p.lineTo(x,y+2.8);p.lineTo(x+3.4,y);p.lineTo(x,y-2.8);p.close()
                c.drawPath(p,stroke=0,fill=1);return
            if piece=="aberto":
                c.circle(x,y,3.6,stroke=1,fill=0)
            elif piece=="chimbal_incerto":
                c.setFont("VeraText",8);c.drawString(x-6.8,y-2,"(");c.drawString(x+2.8,y-2,")")
            c.setLineWidth(1.18)
            c.line(x-2.65,y-2.65,x+2.65,y+2.65);c.line(x-2.65,y+2.65,x+2.65,y-2.65)
        else:
            c.saveState();c.translate(x,y);c.rotate(18)
            c.ellipse(-3.48,-2.42,3.48,2.42,stroke=0,fill=1);c.restoreState()

    def flag(x,y,up,num):
        for k in range(num):
            p=c.beginPath(); sign=-1 if up else 1; yy=y+sign*k*4
            p.moveTo(x,yy);p.curveTo(x+1.0,yy+sign*4,x+8,yy+sign*6,x+4.7,yy+sign*12)
            p.curveTo(x+7,yy+sign*3,x+1.1,yy+sign*8,x,yy+sign*5)
            p.close();c.drawPath(p,stroke=0,fill=1)

    rests={4:0x1D13D,2:0x1D13E,1:0x1D13F}

    def measure(layout,left,right,y):
        xs=lambda s: left+12+(right-left-24)*(s/16)
        for v,tokens in layout.items():
            up=v==1
            stem_y=y+units*7.25 if up else y-units*3.15
            def stem_x(pos):
                return xs(pos)+(2.9 if up else -2.9)
            for i,t in enumerate(tokens):
                x=xs(t.pos)
                if not t.notes:
                    r_y=y+units*(4.2 if len(layout)==2 and up else -.9 if len(layout)==2 else 2)
                    if t.dur==16:
                        c.rect((left+right)/2-3,y+units*3-2.5,6,2.5,stroke=0,fill=1)
                    elif t.dur==8:
                        c.rect(x-2.5,r_y,5,2.3,stroke=0,fill=1)
                    else:
                        glyph(rests[t.dur],x,r_y,{4:13,2:9,1:12}[t.dur])
                    continue
                positions=[y+units*MAPPING[p][2] for p in t.notes]
                for pitch,at in zip(t.notes,positions):
                    head(pitch,x,at)
                sx=stem_x(t.pos)
                end=stem_y if t.beams else (max(positions)+units*2.8 if up else min(positions)-units*2.8)
                c.setLineWidth(.74);c.line(sx,min(positions) if up else max(positions),sx,end)
                if t.dur<4 and not t.beams:
                    flag(sx,end,up,1 if t.dur==2 else 2)
                for level,status in t.beams.items():
                    yy=end + (level-1)*(-4 if up else 4)
                    adjacent=stem_x(tokens[i+1].pos) if i+1<len(tokens) else sx+6
                    if status in {"begin","continue"}: xx=adjacent
                    elif status=="forward hook": xx=min(sx+6, adjacent)
                    elif status=="backward hook": xx=sx-6
                    else: continue
                    c.rect(min(xx,sx)-.15,yy-1.24,abs(xx-sx)+.3,2.48,stroke=0,fill=1)
    score=voices(hits,bars)
    total=(bars+7)//8
    for pg in range(total):
        c.setFillGray(.08);c.setStrokeGray(.12)
        c.setFont("VeraTitle",9);c.drawString(47,h-44,"BATERIA   /   PARTITURA")
        sz = 26
        while sz>11 and c.stringWidth(title,"VeraTitle",sz)>w-96: sz-=1
        c.setFont("VeraTitle",sz);c.drawString(47,h-80,title)
        c.setFont("VeraText",9)
        c.drawString(47,h-103,"Chimbal: X fechado · X circulado aberto · X abaixo pedal · (X) a revisar")
        c.setLineWidth(.65);c.line(47,h-114,w-47,h-114)
        for j in range(4):
            b=8*pg+2*j
            if b>=bars: break
            y=h-207-j*145
            c.setLineWidth(.62)
            for l in range(5):c.line(47,y+units*l,w-47,y+units*l)
            glyph(0x1D125,57,y+units*2,units*2.8)
            start=70
            if b==0:
                c.setFont("VeraTitle",15);c.drawCentredString(75,y+units*2.06,"4");c.drawCentredString(75,y+units*.03,"4")
                c.setFont("VeraTitle",10);c.drawString(57,y+units*8.6,f"Semínima = {float(bpm):g}")
                start=88
            end=w-47
            edges=[start,(start+end)/2,end] if b+1<bars else [start,end]
            for k,(left,right) in enumerate(zip(edges,edges[1:])):
                c.setFont("VeraText",8)
                c.drawString(left+1,y+units*6.1,str(b+k+1))
                measure(score[b+k],left,right,y)
                last=b+k==bars-1
                c.setLineWidth(.65)
                c.line(right-(4 if last else 0),y,right-(4 if last else 0),y+4*units)
                if last:
                    c.setLineWidth(2.15);c.line(right,y,right,y+4*units)
        c.setFont("VeraText",8)
        c.drawString(47,31,"Pauta em duas vozes · mãos com hastes para cima, bumbo com hastes para baixo")
        c.drawRightString(w-47,31,f"{pg+1} / {total}")
        c.showPage()
    c.save();source.close()
