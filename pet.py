"""Original animated red panda, drawn at runtime at the display's pixel density."""
from math import sin,cos,pi
from PySide6.QtCore import Qt,QPointF,QRectF
from PySide6.QtGui import QColor,QPainter,QPainterPath,QPen,QPixmap,QIcon,QFont

INK='#422331'
FUR='#F47740'
MILK='#FFF1D0'
BLUE='#5955BD'

def draw(p,t=0,mood='idle',dx=0,dy=0):
    p.setRenderHint(QPainter.Antialiasing)
    def pen(c,w):
        p.setPen(QPen(QColor(c),w,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin) if c else Qt.NoPen)
    def oval(x,y,a,b,c,edge=None,w=3):
        pen(edge,w)
        p.setBrush(QColor(c))
        p.drawEllipse(QRectF(x-a,y-b,a*2,b*2))
    def curve(data,fill=None,edge=INK,w=3):
        path=QPainterPath(QPointF(*data[0]))
        for q in data[1:]:
            if len(q)==2: path.lineTo(*q)
            elif len(q)==4: path.quadTo(*q)
            else: path.cubicTo(*q)
        if fill: path.closeSubpath()
        pen(edge,w)
        p.setBrush(QColor(fill) if fill else Qt.NoBrush)
        p.drawPath(path)
    def star(x,y,r,col):
        curve([(x+sin(i*pi/5)*r*(.48 if i%2 else 1),y-cos(i*pi/5)*r*(.48 if i%2 else 1)) for i in range(10)],col,None)
    def text(x,y,s,size):
        pen(INK,1)
        f=QFont('Segoe UI')
        f.setPixelSize(size)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QPointF(x,y),s)
    nap=mood=='sleep'
    joy=mood=='joy'
    busy=mood=='busy'
    focus=mood=='focus'
    walk=mood=='walk'
    pulse=sin(t*2.7)
    bounce=abs(sin(t*10))*4 if joy or walk else 0
    oval(78,145,52-bounce,6,'#36402331')
    # Ringed tail
    p.save()
    p.translate(93,124)
    p.rotate((-14 if nap else 0)+sin(t*(5 if joy else 2))*(2 if nap else 9))
    curve([(0,6),(31,18,63,-4,54,-36),(50,-52,29,-51,25,-33),(22,-18,14,-18,0,-18)],FUR,INK,4)
    curve([(27,-34),(31,-48,50,-49,52,-36),(54,-31),(45,-27,36,-29,27,-34)],MILK,None)
    curve([(23,-23),(33,-17,46,-16,54,-19),(53,-12,52,-10),(41,-7,26,-11,15,-18)],'#A94332',None)
    curve([(7,-16),(21,-8,23,0,24,5),(17,7,10,6),(9,-4,6,-7,1,-8)],'#A94332',None)
    p.restore()
    p.save()
    p.translate(0,-bounce)
    for i in [-1,1]:
        oval(70+18*i,137+(sin(t*10)*4*i if walk else 0),12,8,INK,INK)
    curve([(38,122),(38,98,53,90,70,90),(94,90,104,108,101,126),(98,146,42,146,38,122)],'#773B38',INK,4)
    oval(70,122,19,16,'#AB5741')
    for i in [-1,1]:
        oval(70+i*27,119+(i*4*sin(t*10) if walk else 0),8,12,'#5A3032',INK)
    curve([(42,98),(65,109,79,107,98,98),(98,110,85,115,70,116),(54,115,43,112,42,98)],BLUE,INK,3)
    oval(70,115,8,8,'#FFBD45',INK,2.5)
    star(70,115,5.6,'#FFF7C6')
    # Head
    p.translate(70,70+(10 if nap else pulse*1.7))
    p.rotate(5 if nap else (sin(t*4)*4 if busy else dx*3))
    p.translate(-70,-70)
    for side in [-1,1]:
        p.save()
        p.translate(70,0)
        p.scale(side,1)
        p.translate(36,53)
        p.rotate((6 if nap else 0)+max(0,sin(t*3+side)-.84)*58)
        curve([(-21,-11),(-14,-31,9,-42,16,-35),(23,-27,23,-3,17,11)],MILK,INK,4)
        curve([(-11,-12),(-6,-21,7,-33,11,-28),(16,-19,16,-7,13,0)],'#843D39',None)
        p.restore()
    curve([(15,69),(16,40,42,29,63,30),(59,25,56,22),(67,21,74,27,77,30),
           (101,30,123,46,125,69),(131,74,133,78),(130,79,126,81),
           (133,86,123,103,100,105),(85,111,55,111,40,105),(18,103,8,88,14,81),
           (8,78),(9,75,15,69)],FUR,INK,4)
    for side in [-1,1]:
        p.save()
        p.translate(70,0)
        p.scale(side,1)
        curve([(5,91),(15,84,15,64,26,61),(41,56,43,80,55,83),(55,94,42,100,29,101),(17,104,7,104,5,91)],MILK,None)
        curve([(22,69),(33,70,36,85,45,90),(34,97,15,91,15,79)],'#BE4831',None)
        oval(24,53,8,4.7,MILK)
        oval(37,85,6.7,3.5,'#FFA480')
        p.restore()
    oval(70,91,22,14,MILK)
    blink=t%4.63<.135
    for x in [46,94]:
        if nap or blink: curve([(x-7,76),(x,81,x+7,76)],None,INK,3.4)
        elif joy: curve([(x-7,78),(x,66,x+7,78)],None,INK,3.7)
        else:
            x+=dx*3
            y=74+dy*2
            oval(x,y,7.3,9.4,INK)
            oval(x-2,y-3,2.6,2.9,'#FFFFFF')
            oval(x+2,y+4,1.3,1.3,'#FFC694')
    curve([(64,84),(64,80,76,80,76,84),(76,88,70,90,70,90),(70,90,64,88,64,84)],INK,None)
    if joy: oval(70,95,5,5,INK); oval(70,97,3,2,'#FF9285')
    else: curve([(62,92),(65,96,69,94,70,91),(72,95,76,95,78,92)],None,INK,2.3)
    if focus:
        curve([(12,72),(6,-1,134,-1,128,72)],None,INK,10)
        curve([(12,72),(6,-1,134,-1,128,72)],None,'#9C9CFF',5)
        for x in [13,127]:
            oval(x,76,10,17,BLUE,INK,3.5)
            oval(x,76,5,10,'#9C9CFF')
    p.restore()
    if nap:
        text(118,47+pulse*2,'z',15)
        text(130,33+pulse*3,'Z',21)
    elif joy:
        p.save()
        p.translate(129,25+4*pulse)
        curve([(0,9),(-23,-4,-7,-17,0,-8),(8,-17,22,-4,0,9)],'#FF627A',INK,2.3)
        p.restore()
        star(11,43,8,'#FFC445')
    elif busy:
        for i in range(3): oval(107+i*13,13+3*sin(t*6+i),4,4,'#FFF5E0',INK,2)

def icon():
    pm=QPixmap(160,154)
    pm.fill(Qt.transparent)
    p=QPainter(pm)
    draw(p,.8)
    p.end()
    return QIcon(pm)
