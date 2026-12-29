"""Animated Junior and red panda, drawn at runtime at the display's pixel density."""
from math import sin,cos,pi
from PySide6.QtCore import Qt,QPointF,QRectF
from PySide6.QtGui import QColor,QPainter,QPainterPath,QPen,QPixmap,QIcon,QFont

INK='#422331'
FUR='#F47740'
MILK='#FFF1D0'
BLUE='#5955BD'

def draw(p,t=0,mood='idle',dx=0,dy=0,avatar=0,hair=0,beard=0):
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
    if avatar==0:
        # Animated miniature in a violet college hoodie and sneakers.
        skin='#E8A373'
        dark='#271F32'
        haircolor='#35283A'
        p.save()
        p.translate(0,-bounce)
        for side in [-1,1]:
            x=80+side*13
            stride=side*sin(10*t)*5 if walk else 0
            oval(x,130+stride,10,13,'#403852',dark,3)
            oval(x+side*2,141+stride,13,6.5,'#FFF5DE',dark,3)
            curve([(x-6,139+stride),(x+5,139+stride)],None,'#D4954A',2)
        for side in [-1,1]:
            p.save()
            p.translate(80+side*21,103)
            p.rotate(side*(145+sin(13*t)*14 if joy else (18+stride if walk else 10)))
            oval(0,19,6.6,7.3,skin,dark,2.7)
            oval(0,8,9,13,BLUE,dark,3)
            p.restore()
        curve([(54,124),(51,88,72,91,80,91),(107,89,108,110,106,124),(104,135,56,135,54,124)],'#7469D9',dark,3)
        curve([(62,121),(70,114),(90,114),(98,121)],None,BLUE,3)
        for x in [74,86]:
            curve([(x,103),(x,114)],None,MILK,2)
        oval(80,98,31,9,'#998CF7',dark,3)
        p.translate(80,57+pulse*1.6+(7 if nap else 0))
        p.rotate(9 if nap else 4*dx+sin(t*3)*(3 if busy else .8))
        p.translate(-80,-57)
        for x in [36,124]:
            oval(x,71,9,11,skin,dark,3)
            oval(x,72,4,5,'#BA6554')
        curve([(37,58),(35,22,52,18,80,18),(110,18,125,27,123,58),(123,86,117,99,81,101),(46,101,36,88,37,58)],skin,dark,3.4)
        if beard==2:
            curve([(38,68),(45,91,59,90,80,92),(102,91,117,87,122,68),(121,93,107,102,80,102),(55,102,37,93,38,68)],haircolor,dark,2)
        if hair==0:
            curve([(39,69),(32,61,29,42,34,32),(26,32),(41,27,42,11,62,14),(54,7),(85,4,101,8,112,21),(128,20,134,45,122,68),(117,67,116,55,112,48),(102,48,95,39,92,32),(85,43,71,50,51,49),(59,42),(39,46,48,66,39,69)],haircolor,dark,3)
            curve([(42,34),(58,32,70,16,89,19)],None,'#685064',4)
            curve([(64,36),(82,25,86,27)],None,'#564156',3)
        elif hair==1:
            curve([(38,68),(25,32,41,12,80,14),(118,12,134,32,122,68),(117,62,116,54,113,44),(101,32,69,44,52,40),(44,45,44,62,38,68)],haircolor,dark,3)
            curve([(50,31),(60,22,71,24)],None,'#63495A',4)
        else:
            oval(80,36,49,25,haircolor,dark,3)
            for x,y in [(45,42),(56,28),(73,24),(91,25),(110,32),(117,44)]:
                oval(x,y,15,17,haircolor,dark,2)
                oval(x-4,y-7,6,2.5,'#63495A')
        for side in [-1,1]:
            x=80+side*19
            curve([(x-8,57),(x,53,x+8,56)],None,dark,3.7)
            if nap or t%4.6<.14: curve([(x-7,70),(x,75,x+7,70)],None,dark,3)
            elif joy: curve([(x-7,70),(x,59,x+7,70)],None,dark,3.5)
            else:
                oval(x+dx*2,68+dy*2,6.5,8.4,dark)
                oval(x-2+dx*2,65+dy*2,2.4,2.6,'#FFFFFF')
            oval(x+side*7,79,6,3,'#ED8868')
        curve([(79,73),(76,77,82,77)],None,'#B76850',2)
        if beard:
            for side in [-1,1]:
                curve([(80,82),(80+side*6,78,80+side*10,85),(80+side*5,85,80,83)],haircolor,None)
        if joy: oval(80,89,6,4.5,dark); oval(80,91,3.8,2,'#F48985')
        else: curve([(73,87),(80,93,87,87)],None,dark,2.7)
        if focus:
            curve([(32,69),(20,-13,140,-13,128,69)],None,dark,9)
            curve([(32,69),(20,-13,140,-13,128,69)],None,'#A095FF',4)
            for x in [33,127]:
                oval(x,71,9,16,BLUE,dark,3)
                oval(x,71,4,10,'#C1BDFF')
        p.restore()
        if joy:
            star(16,37+pulse,9,'#FFBF45')
            curve([(139,29), (119,15,135,7,139,15),(146,7,159,17,139,29)],'#FF627A',dark,2.2)
        elif nap:
            text(121,34,'z',16)
            text(134,21+pulse,'Z',21)
        elif busy:
            for i in range(3): oval(110+i*14,12+3*sin(t*6+i),4,4,MILK,dark,2)
        return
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

def icon(avatar=0,hair=0,beard=0):
    pm=QPixmap(160,154)
    pm.fill(Qt.transparent)
    p=QPainter(pm)
    draw(p,.8,avatar=avatar,hair=hair,beard=beard)
    p.end()
    return QIcon(pm)
