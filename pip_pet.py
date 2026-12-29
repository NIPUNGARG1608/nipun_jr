"""Nipun Jr. desktop companion. Run with Python 3.10+ and PySide6 Essentials."""
import sys, os, time, random, math, subprocess, traceback, socket
from pathlib import Path
import sqlite3, zipfile, struct, io, base64, re
from PySide6.QtCore import QStandardPaths
from core import REASONER
from PySide6.QtCore import QRectF,QProcess,QAbstractNativeEventFilter
from PySide6.QtGui import QPixmap,QIcon
import updates
PROGRAM=Path(__file__).resolve().parent


WIN=sys.platform=='win32'
BASE=Path(os.environ.get('PIP_PET_HOME',str(Path(os.environ.get('LOCALAPPDATA',Path.home()))/'PipCompanion')))
BASE.mkdir(exist_ok=True,parents=True)

def startup_message(text):
    try: (BASE/'startup.log').write_text(text,encoding='utf-8')
    except OSError: pass
    if WIN:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0,text,'Nipun Jr.',0x10010)
    elif sys.stderr:
        print(text,file=sys.stderr)

if (__name__=='__main__' and PROGRAM==BASE/'app'/updates.APP
        and not {'--check','--install','--session'}.intersection(sys.argv[1:])):
    sys.exit(updates.supervise(BASE,sys.argv[1:],startup_message))

from PySide6.QtWidgets import QDateTimeEdit
from PySide6.QtCore import QDateTime
from core import addressed, reminder_request, LIGHT, memory_error
from PySide6.QtWidgets import (QApplication,QWidget,QLabel,QPushButton,QFrame,QVBoxLayout,QHBoxLayout,
    QMenu,QSystemTrayIcon,QStackedWidget,QScrollArea,QLineEdit,QCheckBox,QMessageBox,QPlainTextEdit,
    QComboBox,QDialog,QFileDialog)
from PySide6.QtCore import (Qt,QPoint,QTimer,QUrl,QEvent,QThread,Signal,QLockFile,QSize)
from PySide6.QtGui import QCursor,QDesktopServices,QPainter,QColor,QFont,QKeyEvent
from core import Store,chat_body,ollama,SMALL,stamp,local_reply,scan_models,choose_model,EMPTY,OFFLINE
from pet import draw,icon
RUNKEY=r'Software\Microsoft\Windows\CurrentVersion\Run'
RUNNAME='PipDesktopPet'
FLAGS=Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint
STYLE="""
QWidget {color:#31283a;font:14px "Segoe UI";background:transparent}
QFrame#card,QDialog {background:#fffaf3;border:1px solid #decfbe;border-radius:23px}
QLabel#name {font-size:22px;font-weight:700;letter-spacing:-0.6px}
QLabel#fine {font-size:12px;color:#73667a}
QLabel#title {font-weight:700;font-size:15px}
QLabel#tag {font-weight:700;font-size:11px;letter-spacing:1.2px;color:#77617b}
QLabel#me {background:#6052ad;color:white;border-radius:16px;padding:12px}
QLabel#them {background:#f3ece4;border-radius:16px;padding:12px}
QFrame#row {background:#f3ece4;border-radius:14px}
QPushButton,QComboBox {border:0;background:#f2eae0;border-radius:12px;padding:8px 11px;font-size:13px;font-weight:600}
QPushButton:hover {background:#eadac9}
QPushButton:pressed {background:#ddc6ae}
QPushButton#primary,QPushButton:checked {background:#6052ad;color:white}
QPushButton#primary:hover,QPushButton:checked:hover {background:#4c408e}
QPushButton#flat {background:transparent;color:#635274;padding:6px}
QPushButton#flat:hover {background:#eee5da}
QPushButton:disabled {color:#9f96ac}
QLineEdit,QPlainTextEdit {background:white;border:1px solid #dfd3cb;border-radius:12px;padding:9px;selection-background-color:#6450af}
QLineEdit:focus,QPlainTextEdit:focus {border:1px solid #8066c9}
QScrollArea {border:none}
QScrollBar:vertical {background:transparent;width:6px}
QScrollBar::handle:vertical {background:#cec2cf;min-height:32px;border-radius:3px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QCheckBox {spacing:8px;padding:5px 0px}
QCheckBox::indicator {width:16px;height:16px;background:white;border:1px solid #c8b7a9;border-radius:5px}
QCheckBox::indicator:checked {background:#6250b0;border:3px solid #d2c4fc;width:12px;height:12px}
QMenu,QComboBox QAbstractItemView,QMessageBox {background:#fffaf3;padding:5px}
QMenu::item {padding:7px 14px;border-radius:6px}
QMenu::item:selected {background:#eee5da}
QToolTip {background:#332c43;color:white;border:none;padding:5px}
"""
def startup(value=None):
    if not WIN: return False
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,RUNKEY,0,winreg.KEY_QUERY_VALUE|winreg.KEY_SET_VALUE) as k:
        if value is True:
            exe=Path(sys.executable).with_name('pythonw.exe')
            if not exe.exists(): exe=Path(sys.executable)
            cmd=subprocess.list2cmdline([str(exe),'-s',str(BASE/'app'/'pip_pet.py'),'--login'])
            winreg.SetValueEx(k,RUNNAME,0,winreg.REG_SZ,cmd)
        elif value is False:
            try: winreg.DeleteValue(k,RUNNAME)
            except FileNotFoundError: pass
        try: return bool(winreg.QueryValueEx(k,RUNNAME)[0])
        except FileNotFoundError: return False

def label(text,style='',wrap=False):
    l=QLabel()
    l.setTextFormat(Qt.PlainText)
    l.setText(text)
    l.setWordWrap(wrap)
    l.setObjectName(style)
    return l
def button(text,fn,style='',tip=''):
    b=QPushButton(text)
    b.setObjectName(style)
    b.clicked.connect(lambda checked=False: fn())
    b.setCursor(Qt.PointingHandCursor)
    if tip: b.setToolTip(tip)
    return b
def line(layout,*items):
    h=QHBoxLayout()
    h.setSpacing(6)
    for x in items:
        if x is None: h.addStretch()
        else: h.addWidget(x)
    layout.addLayout(h)
    return h
def scroll():
    area=QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    inner=QWidget()
    v=QVBoxLayout(inner)
    v.setContentsMargins(1,3,7,3)
    v.setSpacing(10)
    v.setAlignment(Qt.AlignTop)
    area.setWidget(inner)
    return area,v
def clear(v):
    while v.count():
        item=v.takeAt(0)
        if item.widget(): item.widget().deleteLater()
        elif item.layout(): clear(item.layout())
def fit(widget,point,screen):
    r=screen.availableGeometry()
    x=max(r.left(),min(point.x(),r.right()-widget.width()+1))
    y=max(r.top(),min(point.y(),r.bottom()-widget.height()+1))
    widget.move(x,y)
def web(url): return QDesktopServices.openUrl(QUrl(url))
def checkbox(text,checked):
    c=QCheckBox(text)
    c.setChecked(checked)
    return c


LOOKS=['Junior · cartoon','Pip · red panda','My look']
MOODS=('idle','joy','focus','sleep','busy','walk')
PACK_LIMIT=12*1024*1024

def read_look(path):
    """Read only bounded PNG sheets, never extract a downloaded archive."""
    with open(path,'rb') as f: data=f.read(PACK_LIMIT+1)
    if len(data)>PACK_LIMIT: raise ValueError('Too large')
    frames=[]
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sorted(z.namelist()) not in (['poses.png'],['motion.png','poses.png']):
            raise ValueError('Expected a look pack')
        for name in ('poses.png','motion.png'):
            if name not in z.namelist(): continue
            info=z.getinfo(name)
            if info.file_size>PACK_LIMIT or info.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):
                raise ValueError('Unsupported image')
            raw=z.read(info)
            pm=QPixmap()
            if (raw[:8]!=b'\x89PNG\r\n\x1a\n' or raw[12:16]!=b'IHDR'
                or raw[16:24]!=struct.pack('>II',1536,1024)
                or not pm.loadFromData(raw,'PNG') or not pm.hasAlphaChannel()):
                raise ValueError('Expected a transparent 1536 × 1024 PNG')
            frames.append(pm)
    return data,frames

def default_name(idx):
    return 'Pip' if idx==1 else 'Nipun Jr'

def reduced_motion():
    if WIN:
        import ctypes
        on=ctypes.c_int(1)
        if ctypes.windll.user32.SystemParametersInfoW(0x1042,0,ctypes.byref(on),0):
            return not on.value
    return False

class Shortcuts(QAbstractNativeEventFilter):
    """Thread-level Windows hotkeys, active only during this session."""
    def __init__(self,pet):
        super().__init__()
        self.bindings={}
        if not WIN: return
        import ctypes
        self.api=ctypes.windll.user32
        for ident,key,callback in [(1441,'J',pet.quick_chat),(1442,'P',pet.toggle_visible)]:
            if self.api.RegisterHotKey(None,ident,0x4003,ord(key)):
                self.bindings[ident]=callback
            else:
                pet.panel.bubble('Ctrl + Alt + '+key+' is unavailable. Use the tray menu instead.')
        QApplication.instance().installNativeEventFilter(self)
    def nativeEventFilter(self,kind,message):
        if kind==b'windows_dispatcher_MSG':
            import ctypes.wintypes
            msg=ctypes.wintypes.MSG.from_address(int(message))
            if msg.message==0x0312 and msg.wParam in self.bindings:
                QTimer.singleShot(0,self.bindings[msg.wParam])
                return True,0
        return False,0
    def release(self):
        if WIN:
            QApplication.instance().removeNativeEventFilter(self)
            for ident in self.bindings: self.api.UnregisterHotKey(None,ident)

class Pocket(QWidget):
    """Compact controls. Hover never grabs focus or reveals private list text."""
    def __init__(self,pet):
        super().__init__(pet,FLAGS)
        self.pet=pet
        self.mode=''
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        card=QFrame()
        card.setObjectName('card')
        layout.addWidget(card)
        v=QVBoxLayout(card)
        v.setContentsMargins(10,8,10,8)
        self.ask=button('Quick chat',pet.quick_chat,'flat')
        self.activity=button('Activity',lambda:self.present('activity'),'flat')
        self.more=button('Open',lambda:pet.open_panel(1 if self.mode=='activity' else 0),'flat')
        self.dismiss=button('×',self.hide,'flat','Close · Esc')
        line(v,self.ask,self.activity,self.more,self.dismiss)
        self.status=label('','title')
        self.body=label('','',True)
        self.body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.body.setMaximumHeight(146)
        v.addWidget(self.status)
        v.addWidget(self.body)
        self.editor=QWidget()
        form=QHBoxLayout(self.editor)
        form.setContentsMargins(0,0,0,0)
        self.entry=QLineEdit()
        self.entry.setMaxLength(4500)
        self.entry.setPlaceholderText('Ask or add a reminder…')
        self.entry.returnPressed.connect(self.submit)
        form.addWidget(self.entry)
        form.addWidget(pet.voice.button(self.entry))
        form.addWidget(button('↑',self.submit,'primary','Send'))
        v.addWidget(self.editor)
    def hideEvent(self,e):
        if self.pet.voice.target is self.entry: self.pet.voice.stop()
        super().hideEvent(e)
    def keyPressEvent(self,e):
        if e.key()==Qt.Key_Escape: self.hide()
        else: super().keyPressEvent(e)
    def submit(self):
        s=self.entry.text().strip()
        if not s: return
        self.entry.clear()
        self.pet.panel.submit(s)
        if self.isVisible(): self.refresh()
    def present(self,mode):
        self.mode=mode
        self.pet.show()
        self.pet.goal=None
        if mode!='chat' and self.pet.voice.target is self.entry: self.pet.voice.stop()
        hover=mode=='hover'
        self.setFixedWidth(284 if hover else 332)
        self.editor.setVisible(mode=='chat')
        self.status.setVisible(not hover)
        self.dismiss.setVisible(not hover)
        self.ask.setEnabled(mode!='chat')
        self.activity.setEnabled(mode!='activity')
        self.more.setText('List' if mode=='activity' else 'Open')
        self.refresh()
        self.show()
        self.raise_()
        if not hover:
            self.activateWindow()
            if mode=='chat': self.entry.setFocus()
    def refresh(self):
        pet=self.pet
        state=pet.state()
        self.status.setText(pet.db.get('pet')+'   ·   '+state)
        self.activity.setText(state if self.mode=='hover' and state!='Idle' else 'Activity')
        text=''
        if self.mode=='activity':
            text=pet.db.brief()
            if pet.focus:
                text='Focus  %02d:%02d\n'%divmod(max(0,math.ceil(pet.focus-time.time())),60)+text
        elif self.mode=='chat':
            text=pet.panel.latest
        if self.mode=='chat' and pet.panel.worker and pet.panel.worker.route=='chat':
            text='Thinking…'
        self.body.setText(text[:190]+('…' if len(text)>190 else ''))
        self.body.setVisible(bool(text))
        self.body.setToolTip('Open the full panel to see more.')
        self.adjustSize()
        y=pet.y()-self.height()+2
        if y<pet.screen().availableGeometry().top(): y=pet.y()+pet.height()-2
        fit(self,QPoint(pet.geometry().center().x()-self.width()//2,y),pet.screen())

# Fixed commands only. Text for speech is data on stdin, never a shell argument.
LISTEN="""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$choices = [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers()
$info = $choices | Where-Object { $_.Culture.Name -eq (Get-Culture).Name } | Select-Object -First 1
if (!$info) { $info = $choices | Where-Object { $_.Culture.Name -like 'en-*' } | Select-Object -First 1 }
if (!$info) { $info = $choices | Select-Object -First 1 }
if (!$info) { exit 3 }
$r = [System.Speech.Recognition.SpeechRecognitionEngine]::new($info)
try {
    $r.LoadGrammar([System.Speech.Recognition.DictationGrammar]::new())
    $r.SetInputToDefaultAudioDevice()
    [Console]::WriteLine('READY')
    [Console]::Out.Flush()
    $result = $r.Recognize([TimeSpan]::FromSeconds(9))
    if ($result) { [Console]::WriteLine($result.Text) }
} finally { $r.Dispose() }
"""
SPEAK="""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$v = [System.Speech.Synthesis.SpeechSynthesizer]::new()
try {
    $v.SetOutputToDefaultAudioDevice()
    $text = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String([Console]::In.ReadToEnd()))
    $v.Speak($text)
} finally { $v.Dispose() }
"""

class Voice:
    """Speech runs in turn order. No microphone while speaking or waiting for Ollama."""
    def __init__(self,pet):
        self.pet=pet
        self.proc=None
        self.buttons=[]
        self.target=None
        self.active=False
        self.phase=''
        self.pending=None
        self.resume=QTimer(pet)
        self.resume.setSingleShot(True)
        self.resume.timeout.connect(self.next_turn)
    def button(self,target):
        b=button('Mic',lambda:self.listen(target),'','Dictate one message · review before sending')
        self.buttons.append(b)
        return b
    def show(self,text):
        for b in self.buttons: b.setText(text)
    def status(self,text):
        self.phase=text
        panel=self.pet.panel
        panel.talk_button.setText('End talk' if self.active else 'Talk')
        panel.talk_button.setChecked(self.active)
        panel.update_status()
    def release_audio(self):
        proc,self.proc=self.proc,None
        self.target=None
        self.show('Mic')
        if proc:
            if proc.state()!=QProcess.NotRunning:
                proc.kill()
                proc.waitForFinished(1000)
            proc.deleteLater()
    def stop(self):
        self.active=False
        self.pending=None
        self.resume.stop()
        self.release_audio()
        self.status('')
    def toggle(self):
        if self.active:
            self.stop()
            return
        panel=self.pet.panel
        if panel.worker:
            panel.bubble('Wait for the current request to finish, then press Talk.')
            return
        self.stop()
        self.active=True
        if self.pet.db.get('talk_notice')!='seen':
            panel.bubble('Speak when you see Listening. I’ll answer aloud and listen again. Say “stop listening” or press End talk. I’ll ask before saving anything or opening an app or website.')
            self.pet.db.set('talk_notice','seen')
        self.next_turn()
    def next_turn(self):
        panel=self.pet.panel
        if not self.active: return
        if not panel.isVisible() or panel.stack.currentIndex()!=0 or panel.worker:
            self.stop()
            return
        self.target=panel.entry
        self.status('Starting microphone…')
        self.run(LISTEN)
    def listen(self,target):
        if self.active or self.proc:
            self.stop()
            return
        self.target=target
        self.status('Starting microphone…')
        self.run(LISTEN)
    def speak(self,text):
        if not text.strip() or self.target is not None: return
        self.release_audio()
        self.status('Speaking…')
        self.run(SPEAK,text[:650])
    def heard(self,text):
        if not self.active: return
        panel=self.pet.panel
        intent=addressed(text,panel.db.get('pet')).strip(' .!?').casefold()
        if intent in ('stop listening','stop talking','end talk','end conversation','goodbye'):
            self.stop()
            panel.bubble('Voice conversation ended.')
            return
        if self.pending:
            command,self.pending=self.pending,None
            if intent not in ('yes','confirm','yes please','go ahead','do it'):
                panel.bubble('Cancelled. No action taken.')
                self.speak('Cancelled.')
                return
            text=command
        else:
            try: _,action=panel.db.command(text,preview=True)
            except sqlite3.Error:
                self.stop()
                panel.bubble('I couldn’t check that command. Nothing was changed.')
                return
            if action and action[0] in ('confirm','url','app'):
                self.pending=text
                prompt='I heard “'+text+'”. Say yes to confirm or no to cancel.'
                panel.bubble(prompt)
                self.speak(prompt)
                return
            if action and action[0]=='pick':
                self.stop()
                panel.submit(text)
                return
        self.status('Working…')
        panel.submit(text,spoken=True)
        if self.active and not panel.worker:
            self.speak(panel.latest)
    def run(self,script,text=''):
        proc=self.proc=QProcess(self.pet)
        self.output=b''
        self.show('Stop' if text else 'Wait…')
        proc.readyReadStandardOutput.connect(lambda:self.read(proc))
        proc.finished.connect(lambda code,status:self.done(proc,code))
        proc.errorOccurred.connect(lambda error:self.done(proc,1) if error==QProcess.FailedToStart else None)
        QTimer.singleShot(90000 if text else 30000,proc,lambda:self.done(proc,1) if self.proc is proc else None)
        if not WIN:
            self.done(proc,1)
            return
        exe=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32/WindowsPowerShell/v1.0/powershell.exe'
        proc.start(str(exe),['-NoProfile','-NonInteractive','-WindowStyle','Hidden','-Command',script])
        if text: proc.write(base64.b64encode(text.encode('utf8')))
        proc.closeWriteChannel()
    def read(self,proc):
        if proc is not self.proc: return
        self.output+=bytes(proc.readAllStandardOutput())
        if self.target is not None and b'READY' in self.output:
            self.show('Stop')
            self.status('Listening…')
    def done(self,proc,code):
        if self.proc is not proc: return
        self.read(proc)
        target=self.target
        msg=self.output.decode('utf-8-sig','replace').partition('READY')[2].strip()
        self.release_audio()
        self.status('')
        if target is not None:
            if not code and msg:
                if self.active:
                    self.heard(msg)
                    return
                if isinstance(target,QLineEdit): target.insert(msg)
                else: target.insertPlainText(msg)
                target.setFocus()
            else:
                self.stop()
                if not code:
                    self.pet.panel.bubble('No speech detected. Microphone off.')
                    return
                reason=('Windows has no compatible speech recognizer installed.' if code==3 else
                    'Check microphone permissions, the default microphone and your Windows speech language.')
                QMessageBox.information(target.window(),'Voice input',reason+' You can also click in the text field and press Win + H for Windows online dictation.')
        elif code:
            self.stop()
            self.pet.panel.read_aloud.setChecked(False)
            QMessageBox.information(self.pet,'Speech','Spoken replies are off. Check your Windows voice and speaker settings.')
        elif self.active:
            self.status('Resuming…')
            self.resume.start(550)

class Worker(QThread):
    progress=Signal(str)
    def __init__(self,route,body):
        super().__init__()
        self.route=route
        self.body=body
        self.error=''
        self.answer=''
        self.sock=None
    def attach(self,sock):
        self.sock=sock
        if self.isInterruptionRequested(): self.cancel()
    def cancel(self):
        self.requestInterruption()
        if self.sock is not None:
            try: self.sock.shutdown(socket.SHUT_RDWR)
            except OSError: pass
    def run(self):
        try:
            if self.route=='scan':
                self.answer=scan_models(register=self.attach)
                return
            if self.route in ('chat','test'):
                self.answer=local_reply(self.body,self.progress.emit,register=self.attach)
            else:
                self.answer=ollama(self.route,self.body,self.progress.emit,register=self.attach)
            if not self.answer: raise RuntimeError('The model returned no text. Try again.')
        except RuntimeError as e: self.error=str(e)
        except TimeoutError:
            self.error='Ollama timed out. Check that it is running or choose a smaller model in Settings.'
        except Exception:
            self.error=OFFLINE

class GithubJob(QThread):
    def __init__(self,info=None):
        super().__init__()
        self.info=info
        self.payload=None
        self.error=''
    def run(self):
        try:
            if self.info is None: self.info=updates.check()
            else: self.payload=updates.download(self.info)
        except Exception as e:
            self.error=str(e)[:180]

class ChatBox(QPlainTextEdit):
    sent=Signal()
    def keyPressEvent(self,event):
        if event.key() in (Qt.Key_Return,Qt.Key_Enter) and not event.modifiers()&Qt.ShiftModifier:
            self.sent.emit()
        else: super().keyPressEvent(event)

class ReminderDialog(QDialog):
    """Only the explicit Save button creates an alert."""
    def __init__(self,parent,title=''):
        super().__init__(parent,Qt.Dialog|Qt.WindowStaysOnTopHint)
        self.setWindowTitle('Nipun Jr. • Reminder')
        self.setFixedWidth(362)
        self.setModal(True)
        self.setStyleSheet('QDialog {background:#fffaf3;border-radius:0} QDateTimeEdit {background:white;border:1px solid #d3c8d7;border-radius:9px;padding:8px;} QCalendarWidget QWidget {background:white;color:#31283a;} QCalendarWidget QToolButton {background:#6554b3;color:white}')
        v=QVBoxLayout(self)
        v.setContentsMargins(18,18,18,18)
        v.setSpacing(11)
        v.addWidget(label('Set a reminder','name'))
        v.addWidget(label('Nothing is scheduled until you save.','fine'))
        self.title=QLineEdit()
        self.title.setPlaceholderText('What should I remind you about?')
        self.title.setMaxLength(500)
        self.title.setText(title[:500])
        v.addWidget(self.title)
        v.addWidget(label('DATE & TIME   ·   LOCAL','tag'))
        self.when=QDateTimeEdit()
        self.when.setCalendarPopup(True)
        self.when.setDisplayFormat('ddd, dd MMM yyyy   hh:mm:ss AP')
        self.later(15)
        v.addWidget(self.when)
        line(v,*[button(cap,lambda n=n:self.later(n)) for cap,n in [('10 min',10),('30 min',30),('1 hour',60)]])
        self.daily=checkbox('Repeat daily',False)
        v.addWidget(self.daily)
        self.error=label('','fine',True)
        v.addWidget(self.error)
        self.save=button('Save reminder',self.commit,'primary')
        line(v,button('Cancel',self.reject),None,self.save)
        for b in self.findChildren(QPushButton): b.setAutoDefault(False)
        self.title.setFocus()
    def later(self,n):
        d=QDateTime.currentDateTime().addSecs(n*60)
        self.when.setDateTime(d)
    def commit(self):
        title=self.title.text().strip()
        ts=self.when.dateTime().toSecsSinceEpoch()
        if not title:
            self.error.setText('Enter what you want to remember.')
        elif ts<=time.time():
            self.error.setText('Choose a time in the future.')
        else:
            try: self.receipt=self.parent().db.save_alarm(title,ts,self.daily.isChecked())
            except sqlite3.Error:
                self.error.setText('Could not save to disk. Check available space.')
                return
            self.accept()


class Panel(QWidget):
    def __init__(self,pet):
        super().__init__(None,FLAGS)
        self.pet=pet
        self.db=pet.db
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle('Nipun Jr. • Desktop companion')
        self.setFixedSize(400,min(572,pet.screen().availableGeometry().height()-12))
        outer=QVBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        card=QFrame()
        card.setObjectName('card')
        outer.addWidget(card)
        v=QVBoxLayout(card)
        v.setContentsMargins(18,16,18,16)
        v.setSpacing(11)
        self.face=label('')
        self.face.setPixmap(self.pet.face_icon().pixmap(48,48))
        self.title=label('','name')
        self.status=label('','fine')
        self.head=QWidget()
        h=QVBoxLayout(self.head)
        h.setContentsMargins(3,0,0,0)
        h.setSpacing(0)
        h.addWidget(self.title)
        h.addWidget(self.status)
        self.head.setMaximumWidth(185)
        self.petmenu=QMenu('Pets',self)
        self.switcher=QPushButton('Pets  ')
        self.switcher.setMenu(self.petmenu)
        close=button('×',self.hide,'flat','Close panel · Esc')
        close.setStyleSheet('font-size:24px;')
        line(v,self.face,self.head,None,self.switcher,close)
        self.latest=''
        self.tabs=[]
        nav=QHBoxLayout()
        nav.setSpacing(5)
        v.addLayout(nav)
        for i,title in enumerate(['Chat','List','Notes','Settings']):
            b=button(title,lambda i=i:self.tab(i))
            b.setCheckable(True)
            nav.addWidget(b,1)
            self.tabs.append(b)
        self.tools=QWidget()
        tools=QHBoxLayout(self.tools)
        tools.setContentsMargins(0,0,0,0)
        tools.setSpacing(6)
        self.think=QPushButton('Think')
        self.think.setCheckable(True)
        self.think.setToolTip('Ask a supported local model to reason before answering')
        self.think.setChecked(False)
        self.think.clicked.connect(self.change_thinking)
        self.mylook=button('My look',self.pet.activate_look,'','Select the personal cartoon from Downloads')
        self.talk_button=button('Talk',self.pet.voice.toggle,'','Start a spoken conversation. Hide the panel to stop.')
        self.talk_button.setCheckable(True)
        self.talk_button.setStyleSheet('QPushButton {background:#d6eee3;color:#245449} QPushButton:checked {background:#944053;color:white}')
        for w in (self.think,self.mylook,self.talk_button): tools.addWidget(w,1)
        v.addWidget(self.tools)
        self.reason_status=''
        self.stop_job=button('Stop current AI request',lambda:self.worker.cancel() if self.worker else None)
        self.stop_job.hide()
        v.addWidget(self.stop_job)
        self.stack=QStackedWidget()
        v.addWidget(self.stack,1)
        self.chats,self.talk=scroll()
        self.stack.addWidget(self.chats)
        self.lists,self.rows=scroll()
        self.stack.addWidget(self.lists)
        self.notes,self.book=scroll()
        self.stack.addWidget(self.notes)
        sa,opt=scroll()
        self.settings_scroll=sa
        self.stack.addWidget(sa)
        self.worker=None
        self.history=[]
        self.models={}
        self.selected=""
        self.github_job=None
        self.release=None
        self.restart=False
        self.make_settings(opt)
        self.daily=QTimer(self)
        self.daily.timeout.connect(self.check_daily)
        self.daily.start(3600_000)
        self.quick=QWidget()
        quick=QHBoxLayout(self.quick)
        quick.setContentsMargins(0,0,0,0)
        for title,cmd in [('My day','today'),('Focus 25','focus 25'),('Remind me','@reminder'),('Help','help')]:
            quick.addWidget(button(title,lambda s=cmd:self.fill(s)))
        v.addWidget(self.quick)
        self.editor=QWidget()
        e=QHBoxLayout(self.editor)
        e.setContentsMargins(0,0,0,0)
        self.entry=ChatBox()
        self.entry.setPlaceholderText('Type a command or chat…')
        self.entry.setFixedHeight(64)
        self.entry.setToolTip('Enter to send · Shift + Enter for a new line')
        self.entry.sent.connect(self.send)
        e.addWidget(self.entry)
        e.addWidget(pet.voice.button(self.entry))
        send=button('↑',self.send,'primary','Send')
        send.setFixedSize(46,46)
        send.setStyleSheet('font-size:21px;')
        e.addWidget(send)
        v.addWidget(self.editor)
        self.tab(0)
        self.welcome()
        self.drag=None
    def mousePressEvent(self,e):
        if e.position().y()<74: self.drag=e.globalPosition().toPoint()-self.pos()
    def mouseMoveEvent(self,e):
        if self.drag is not None:
            pt=e.globalPosition().toPoint()
            fit(self,pt-self.drag,QApplication.screenAt(pt) or self.screen())
    def mouseReleaseEvent(self,e): self.drag=None
    def keyPressEvent(self,e):
        if e.key()==Qt.Key_Escape: self.hide()
    def sync_looks(self):
        menu=self.petmenu
        menu.clear()
        available=LOOKS if self.pet.sheets else LOOKS[:2]
        box=self.appearance['avatar']
        box.blockSignals(True)
        box.clear()
        box.addItems(available)
        box.setCurrentIndex(self.pet.look[0])
        box.blockSignals(False)
        for i,caption in enumerate(available):
            act=menu.addAction(caption)
            act.setCheckable(True)
            act.setChecked(i==self.pet.look[0] and not self.pet.mini)
            act.triggered.connect(lambda checked=False,n=i:self.pet.change_look('avatar',n))
        menu.addSeparator()
        self.mini_action=menu.addAction('Mini · controls only')
        self.mini_action.setCheckable(True)
        self.mini_action.setChecked(self.pet.mini)
        self.mini_action.triggered.connect(self.pet.set_mini)
        menu.addAction('Import look…',self.pet.import_look)
        self.appearance['hair'].setEnabled(self.pet.look[0]==0)
        self.appearance['beard'].setEnabled(self.pet.look[0]==0)
        self.outfit.setEnabled(self.pet.look[0]==2)
        self.mylook.setText('My look ✓' if self.pet.look[0]==2 and not self.pet.mini else 'My look')
    def hideEvent(self,event):
        if self.pet.voice.active or self.pet.voice.target is self.entry: self.pet.voice.stop()
        super().hideEvent(event)
    def welcome(self):
        self.bubble('Hey '+self.db.get('owner','friend')+'! I’m '+self.db.get('pet','Nipun Jr')+'. Drag me anywhere. Click me when you need a hand.')
        if self.db.items('task') or self.db.items('alarm'):
            self.bubble(self.db.brief())
            return
        self.bubble('Tap Talk to speak or My look to use your cartoon. Try “remind me in 30 seconds to stretch”.')
        if not self.ai.isChecked(): self.bubble('My commands work offline. For free-form chat, enable local AI in Settings.')
    def bubble(self,s,mine=False):
        if not mine: self.latest=s
        w=label(s,'me' if mine else 'them',True)
        w.setTextInteractionFlags(Qt.TextSelectableByMouse)
        w.ensurePolished()
        width=min(310,max(64,max((w.fontMetrics().horizontalAdvance(a) for a in s.splitlines()),default=0)+30))
        w.setFixedWidth(width)
        w.setFixedHeight(max(w.heightForWidth(width),45))
        self.talk.addWidget(w,0,Qt.AlignRight if mine else Qt.AlignLeft)
        if self.talk.count()>80: self.talk.takeAt(0).widget().deleteLater()
        if w.height()>self.chats.viewport().height() and not mine:
            QTimer.singleShot(48,w,lambda:self.chats.verticalScrollBar().setValue(w.y()))
        else: self.bottom()
    def bottom(self):
        bar=self.chats.verticalScrollBar()
        QTimer.singleShot(40,bar,lambda:bar.setValue(bar.maximum()))
    def tab(self,i):
        if i!=0 and (self.pet.voice.active or self.pet.voice.target is self.entry): self.pet.voice.stop()
        self.tools.setVisible(i==0)
        self.stack.setCurrentIndex(i)
        for j,b in enumerate(self.tabs): b.setChecked(i==j)
        self.quick.setVisible(i==0)
        self.editor.setVisible(i!=3)
        self.entry.setPlaceholderText(['Type a command or chat…','Add a task or type “remind me …”','Save a new note…',''][i])
        if i==0: self.bottom()
        self.refresh()
        if i!=3: self.entry.setFocus()
    def refresh(self):
        self.title.setText(self.title.fontMetrics().elidedText(self.db.get('pet','Nipun Jr'),Qt.ElideRight,176))
        self.alarm_count=len(self.db.items('alarm'))
        self.pet.check_focus()
        self.update_status()
        i=self.stack.currentIndex()
        if i not in (1,2): return
        v=self.book if i==2 else self.rows
        clear(v)
        if i==1:
            v.addWidget(button('+  New reminder',lambda:self.pick_reminder(),'primary'))
        groups=[('note','SAVED NOTES','Your notes will appear here.')] if i==2 else [
            ('focus','FOCUS',''),('alarm','REMINDERS','Try “remind me in 10 min to stretch”.'),('task','OPEN TASKS','Type a task below to add it.')]
        for kind,heading,empty in groups:
            rows=self.db.items(kind)
            if not rows and not empty: continue
            v.addWidget(label(heading+'    '+str(len(rows)),'tag'))
            if not rows: v.addWidget(label(empty,'fine',True))
            for row in rows:
                box=QFrame()
                box.setObjectName('row')
                h=QHBoxLayout(box)
                h.setContentsMargins(10,10,8,10)
                idx=row['id']
                title=row['title']
                if kind=='task':
                    h.addWidget(button('✓',lambda n=idx:self.complete(n),'flat','Finish task'))
                    title=f'#{idx}   '+title
                text=label(title,'',True)
                text.setTextInteractionFlags(Qt.TextSelectableByMouse)
                text.setMaximumWidth(245)
                block=QVBoxLayout()
                if row['due']: block.addWidget(label(('Daily · ' if row['daily'] else '')+stamp(row['due']),'fine'))
                block.addWidget(text)
                h.addLayout(block,1)
                if kind=='task':
                    text.setMaximumWidth(154)
                    h.addWidget(button('Remind',lambda t=row['title']:self.pick_reminder(t),'flat','Schedule an alert for this task'))
                h.addWidget(button('×',lambda n=idx:self.remove(n),'flat','Remove'))
                v.addWidget(box)
    def update_status(self):
        self.tabs[1].setText('List'+(' · '+str(self.alarm_count) if getattr(self,'alarm_count',0) else ''))
        if self.pet.voice.phase: value=self.pet.voice.phase
        elif self.pet.blocked: value='Check Local AI in Settings'
        elif self.worker: value={'pull':'Downloading…','scan':'Checking Ollama…'}.get(self.worker.route,'Thinking…')
        elif self.pet.focus:
            left=max(0,math.ceil(self.pet.focus-time.time()))
            value='Focus   %02d:%02d'%divmod(left,60)
        elif self.ai.isChecked() and self.selected: value=(self.reason_status or 'Local')+'  ·  '+self.selected[:25]
        else: value='Offline commands'
        self.status.setText(self.status.fontMetrics().elidedText(value,Qt.ElideRight,176))
    def remove(self,idx):
        if QMessageBox.question(self,'Remove','Remove this item?')==QMessageBox.Yes:
            self.db.delete(idx)
            self.refresh()
            self.pet.sync_alert()
    def complete(self,idx):
        self.db.finish(idx)
        self.pet.pet_me()
        self.refresh()
    def pick_reminder(self,title=''):
        if getattr(self,'picker_dialog',None) and self.picker_dialog.isVisible():
            self.picker_dialog.raise_()
            return
        dlg=ReminderDialog(self,title)
        self.picker_dialog=dlg
        def finish(result):
            if result:
                if self.entry.toPlainText().strip()==title: self.entry.clear()
                self.tab(0)
                self.bubble(dlg.receipt)
                self.pet.pet_me()
            else:
                self.tab(0)
                self.bubble('Cancelled. No new reminder was saved.')
            self.picker_dialog=None
            dlg.deleteLater()
        dlg.finished.connect(finish)
        dlg.open()
    def fill(self,s):
        if s=='@reminder':
            self.pick_reminder(self.entry.toPlainText().strip())
            return
        if s.endswith(' '):
            self.entry.setPlainText(s)
            self.entry.moveCursor(self.entry.textCursor().MoveOperation.End)
            self.entry.setFocus()
        else: self.submit(s)
    def send(self):
        text=self.entry.toPlainText().strip()
        if not text: return
        i=self.stack.currentIndex()
        if i==2: text='note '+text
        elif i==1:
            raw=addressed(text,self.db.get('pet','Nipun Jr'))
            if reminder_request(raw) is None and not raw.lower().startswith(('task ','focus ','todo ')):
                text='task '+text
        self.entry.clear()
        self.submit(text,i)
    def submit(self,s,i=0,spoken=False):
        if not spoken and self.pet.voice.active: self.pet.voice.stop()
        if len(s)>4500:
            self.entry.setPlainText(s)
            QMessageBox.information(self,'Long message','Keep messages under 4,500 characters.')
            return
        if i==0 and self.pet.pet_command(s): return
        try: answer,action=self.db.command(s)
        except sqlite3.Error:
            self.entry.setPlainText(s)
            self.bubble('Could not verify the save. Check List before trying again.')
            self.tab(0)
            return
        if action and action[0]=='pick':
            if not self.isVisible(): self.pet.open_panel()
            self.tab(0)
            self.bubble(s,True)
            self.pick_reminder(action[1])
            return
        if i and answer and answer.startswith(('Added task','I’ll remember')):
            self.refresh()
            self.pet.pet_me()
            return
        self.tab(0)
        self.bubble(s,True)
        if action:
            try:
                if action[0]=='url':
                    if not web(action[1]): raise OSError
                elif WIN:
                    subprocess.Popen([str(Path(os.environ['SystemRoot'])/'System32'/action[1])])
                else: raise OSError
            except OSError: answer='I couldn’t open that here.'
        if answer is not None:
            self.bubble(answer)
            if self.read_aloud.isChecked() and not spoken: self.pet.voice.speak(answer)
            if answer.startswith('Done.'): self.pet.pet_me()
        elif self.worker:
            self.bubble('I’m still busy. Please resend that once I’m done.')
        elif self.ai.isChecked() and self.selected:
            self.last_question=s
            payload=chat_body(self.db,self.history,s,self.selected)
            if spoken:
                payload['messages'][0]['content']+=' This is a spoken conversation. Give a natural, short answer, usually under 80 words. Avoid tables or markdown.'
            self.job('chat',payload,spoken=spoken)
        elif not self.models:
            self.bubble('Free chat needs a local model. Open Settings → Local AI. Reminders, tasks and notes work now.\n\n'+self.result.text())
        else:
            self.bubble('I don’t recognise that command. Type “help” to see the shortcuts, or enable local AI in Settings for conversation.')
        self.refresh()
    def check_daily(self):
        if self.auto_updates.isChecked() and time.time()-float(self.db.get('last_check','0'))>=86400:
            self.start_check()
    def start_check(self,download=False):
        if self.github_job: return
        if download and not self.release: return
        self.github_job=GithubJob(self.release if download else None)
        self.update_msg.setText('Downloading update…' if download else 'Checking GitHub…')
        for b in (self.check_btn,self.install_btn,self.revert_btn): b.setEnabled(False)
        self.github_job.finished.connect(self.end_check)
        self.github_job.start()
    def end_check(self):
        job=self.github_job
        self.github_job=None
        job.deleteLater()
        for b in (self.check_btn,self.install_btn,self.revert_btn): b.setEnabled(True)
        if job.error:
            self.update_msg.setText('Update unavailable. Offline commands still work. '+job.error)
        elif job.payload is not None:
            self.apply_build(job.payload,job.info['version'])
        else:
            self.db.set('last_check',time.time())
            if updates.number(job.info['version'])>updates.number(updates.VERSION):
                self.release=job.info
                self.install_btn.show()
                notice='Version '+job.info['version']+' is available.'
                self.update_msg.setText(notice)
                self.tabs[3].setText('Settings •')
                if self.pet.tray.isVisible():
                    self.pet.tray.showMessage('Nipun Jr.',notice+' Open Settings to update.')
            else:
                self.release=None
                self.install_btn.hide()
                self.tabs[3].setText('Settings')
                self.update_msg.setText('You have the latest version.')
    def confirm_change(self,undo=False):
        if self.worker or self.github_job:
            self.update_msg.setText('Finish the current request first.')
            return
        if PROGRAM!=BASE/'app'/updates.APP:
            self.update_msg.setText('In-app updates require the Windows installation.')
            return
        question='Restore the previous app?' if undo else 'Install the update from NIPUNGARG1608/nipun_jr?'
        if QMessageBox.question(self,'Nipun Jr.',question+' Saved data will be backed up. Restarting clears this chat.',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes: return
        if undo:
            try: self.apply_build((BASE/updates.PREVIOUS).read_bytes(),None)
            except OSError as e: self.update_msg.setText(str(e))
        else: self.start_check(True)
    def apply_build(self,data,version):
        if self.worker:
            self.update_msg.setText('An AI job started. Finish it and retry the update.')
            return
        try:
            updates.install(BASE,data,version,self.db.backup)
        except Exception as e:
            self.update_msg.setText('Install stopped. Your current version is unchanged. '+str(e)[:120])
            return
        self.restart=True
        self.pet.quit()
    def make_settings(self,opt):
        opt.addWidget(label('NIPUN JR.   /   '+updates.VERSION,'tag'))
        self.update_msg=label('Updates come from GitHub. Your data stays here.','fine',True)
        opt.addWidget(self.update_msg)
        self.check_btn=button('Check for updates',self.start_check)
        self.install_btn=button('Update and restart',self.confirm_change,'primary')
        self.revert_btn=button('Restore previous app',lambda:self.confirm_change(True),'flat')
        opt.addWidget(self.install_btn)
        self.install_btn.hide()
        line(opt,self.check_btn,self.revert_btn)
        self.revert_btn.setVisible((BASE/updates.PREVIOUS).is_file())
        self.auto_updates=checkbox('Check GitHub daily',self.db.get('daily_updates','1')=='1')
        self.auto_updates.toggled.connect(lambda on:self.option('daily_updates',on))
        opt.addWidget(self.auto_updates)
        opt.addWidget(label('CHARACTER','tag'))
        self.appearance={}
        for n,cap,choices in [('avatar','Companion',LOOKS),('hair','Hair',['Swept','Short','Wavy']),('beard','Facial hair',['Clean shaven','Moustache','Short beard'])]:
            field=QComboBox()
            self.appearance[n]=field
            field.addItems(choices)
            field.setCurrentIndex(int(self.db.get(n,'0')))
            field.currentIndexChanged.connect(lambda value,key=n:self.pet.change_look(key,value))
            line(opt,label(cap),None,field)
        self.outfit=QComboBox()
        self.outfit.addItems(['Automatic','Everyday','Celebrate','Focus','Sleep','Work','Walk'])
        self.outfit.setCurrentIndex(self.pet.outfit)
        self.outfit.currentIndexChanged.connect(self.pet.change_outfit)
        line(opt,label('My look · pose'),None,self.outfit)
        self.sync_looks()
        line(opt,button('Import look…',self.pet.import_look),button('Move to corner',self.pet.corner))
        opt.addWidget(label('Hair and facial hair apply to the built-in Junior. My look uses the artwork in your private ZIP.','fine',True))
        opt.addWidget(label('VOICE','tag'))
        self.read_aloud=checkbox('Speak replies aloud',self.db.get('speak')=='1')
        self.read_aloud.toggled.connect(lambda on:self.option('speak',on))
        opt.addWidget(self.read_aloud)
        opt.addWidget(label('Talk starts spoken conversation. Wait for Listening. Say “stop listening” or press End talk to finish. Mic only drafts a message. Spoken conversation uses local Windows speech and reads replies even when the checkbox is off.','fine',True))
        opt.addWidget(label('LOCAL AI','tag'))
        self.result=label('Checking Ollama…','fine',True)
        opt.addWidget(self.result)
        self.picker=QComboBox()
        self.picker.setMinimumWidth(0)
        self.picker.setMaximumWidth(340)
        self.picker.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.picker.currentIndexChanged.connect(self.change_model)
        opt.addWidget(self.picker)
        self.ai=checkbox('Use local AI for conversation',self.db.get('ai','1')=='1')
        self.ai.toggled.connect(lambda on:self.option('ai',on))
        opt.addWidget(self.ai)
        self.refresh_models=button('Refresh models',self.scan)
        self.try_model=button('Test response',self.probe)
        line(opt,self.refresh_models,self.try_model)
        opt.addWidget(label('Chat shares your profile, recent chat, selected notes and list with local Ollama. The test uses a sample prompt only.','fine',True))
        self.download=button('Download Qwen 3.5 4B  ·  3.3 GB',lambda:self.job('pull',{'model':SMALL,'stream':True}))
        self.light=button('Download lighter Qwen 2.5 1.5B',lambda:self.job('pull',{'model':LIGHT,'stream':True}))
        self.reasoner=button('Get Qwen3 1.7B · thinking · 1.4 GB',lambda:self.job('pull',{'model':REASONER,'stream':True}))
        opt.addWidget(self.reasoner)
        opt.addWidget(self.light)
        opt.addWidget(self.download)
        opt.addWidget(button('Get Ollama for Windows ↗',lambda:web('https://ollama.com/download/windows'),'flat'))
        opt.addWidget(label('MAKE IT YOURS','tag'))
        self.pname=QLineEdit(self.db.get('pet','Nipun Jr'))
        self.owner=QLineEdit(self.db.get('owner','friend'))
        for w in (self.pname,self.owner): w.setMaxLength(18)
        line(opt,label('Pet name'),self.pname)
        line(opt,label('Your name'),self.owner)
        self.about=QPlainTextEdit(self.db.get('about','I prefer practical, direct feedback.'))
        self.about.setFixedHeight(94)
        opt.addWidget(label('What local AI should know about you','fine'))
        opt.addWidget(self.about)
        opt.addWidget(button('Save profile',self.save_profile,'primary'))
        opt.addWidget(label('DESKTOP','tag'))
        try: enabled=startup()
        except OSError: enabled=False
        self.auto=checkbox('Start when I sign in to Windows',enabled)
        self.auto.setEnabled(WIN)
        self.auto.toggled.connect(self.autorun)
        opt.addWidget(self.auto)
        for k,cap in [('roam','Wander near my chosen spot'),('still','Reduce motion'),('quiet','Silent reminders')]:
            check=checkbox(cap,self.db.get(k)=='1')
            check.toggled.connect(lambda on,key=k:self.option(key,on))
            opt.addWidget(check)
        size=QComboBox()
        size.addItems(['Small','Medium','Large'])
        size.setCurrentIndex(int(self.db.get('size','1')))
        size.currentIndexChanged.connect(self.pet.change_size)
        line(opt,label('Pet size'),None,size)
        opt.addWidget(label('YOUR DATA','tag'))
        opt.addWidget(label('Chat clears on exit. Database backups include your profile, settings and lists. Keep your look ZIP separately.','fine',True))
        opt.addWidget(button('Save a backup…',self.backup))
        line(opt,button('Open data folder',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(BASE)))),button('Clear chat',self.reset_chat))
        opt.addWidget(button('Quit desktop pet',self.pet.quit,'flat'))
    def change_thinking(self,on):
        self.reason_status=''
        if not self.ai.isChecked() or not self.selected:
            self.think.setChecked(False)
            self.tab(3)
            self.settings_scroll.ensureWidgetVisible(self.try_model,0,145)
            return
        self.db.set('reasoning',int(on))
        self.update_status()
    def ai_progress(self,note):
        if not self.worker or self.sender()!=self.worker: return
        self.result.setText(note)
        if note.startswith('Reasoning enabled'): self.reason_status='Think'
        elif note.startswith('Standard chat') or note.startswith('Reasoning returned'):
            if self.reason_status!='Standard' and self.worker.route=='chat':
                self.bubble(note+'. Using standard chat for this reply.')
            self.reason_status='Standard'
    def scan(self):
        self.job('scan',{})
    def set_models(self,models,error=''):
        self.models=models
        self.reason_status=''
        self.selected=choose_model(models,self.db.get('chat_model'))
        self.picker.blockSignals(True)
        self.picker.clear()
        for name,size in sorted(models.items()):
            self.picker.addItem(f'{name}   ·   {size/1e9:.1f} GB',name)
        if not models: self.picker.addItem('No local model')
        else: self.picker.setCurrentIndex(self.picker.findData(self.selected))
        self.picker.blockSignals(False)
        self.think.setChecked(bool(self.selected and self.ai.isChecked() and self.db.get('reasoning','1')=='1'))
        self.result.setText(error or (self.describe() if models else EMPTY))
        self.update_status()
    def describe(self):
        count=len(self.models)
        note=' Large model. Test its speed before relying on it.' if self.models.get(self.selected,0)>10_000_000_000 else ''
        return f'{count} local model'+('s' if count!=1 else '')+' found.'+note
    def change_model(self,index):
        name=self.picker.itemData(index)
        if name in self.models:
            self.pet.blocked=False
            self.selected=name
            self.reason_status=''
            self.db.set('chat_model',name)
            self.result.setText(self.describe())
            self.update_status()
    def probe(self):
        if self.selected:
            self.job('test',{'model':self.selected,'reasoning':self.think.isChecked(),'stream':False,'keep_alive':'2m',
                     'options':{'num_ctx':4096,'num_predict':128},
                     'messages':[{'role':'user','content':'Reply with just the word Ready.'}]})
    def backup(self):
        import datetime
        path,_=QFileDialog.getSaveFileName(self,'Save a new backup',str(Path.home()/('Nipun-Jr-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.sqlite3')),'SQLite (*.sqlite3)',options=QFileDialog.DontConfirmOverwrite)
        if not path: return
        try: self.db.backup(path)
        except Exception as exc:
            QMessageBox.warning(self,'Could not back up',str(exc))
            return
        QMessageBox.information(self,'Backup saved','Keep the backup somewhere private. It includes your notes, settings, tasks and reminders.')
    def reset_chat(self):
        if self.worker: return QMessageBox.information(self,'Nipun Jr.','Please wait for the current job to finish.')
        clear(self.talk)
        self.history.clear()
        self.tab(0)
        self.welcome()
    def option(self,k,on):
        self.db.set(k,int(on))
        if k=='ai': self.think.setChecked(bool(on and self.selected and self.db.get('reasoning','1')=='1'))
        if k=='roam': self.pet.roam=on
        if k=='speak' and not on: self.pet.voice.stop()
        if k=='still':
            self.pet.still=on or reduced_motion()
            if self.pet.still: self.pet.goal=None
        self.update_status()
    def autorun(self,val):
        try: startup(val)
        except OSError:
            self.auto.blockSignals(True)
            self.auto.setChecked(not val)
            self.auto.blockSignals(False)
            QMessageBox.warning(self,'Windows','Windows did not allow the app to change the sign-in setting.')
    def save_profile(self):
        self.pet.name(self.pname.text())
        self.pname.setText(self.db.get('pet'))
        self.db.set('owner',self.owner.text().strip() or 'friend')
        self.db.set('about',self.about.toPlainText().strip()[:900])
        self.tab(0)
        self.bubble('Saved. It’s you and me, '+self.db.get('owner')+'.')
        self.pet.pet_me()
    def job(self,route,body,retry=False,spoken=False):
        if self.worker: return
        if not retry and route in ('test','chat') and not body.get('reasoning'): self.reason_status=''
        self.started_at=time.monotonic()
        self.pet.blocked=False
        self.worker=Worker(route,body)
        self.worker.retry=retry
        self.worker.spoken=spoken
        self.stop_job.show()
        for w in (self.think,self.reasoner,self.download,self.light,self.picker,self.refresh_models,self.try_model,self.ai): w.setEnabled(False)
        if route=='scan': self.result.setText('Checking local Ollama…')
        if route=='test': self.result.setText('Loading the model and testing a short reply…')
        if route=='pull': self.result.setText('Connecting to Ollama…')
        self.worker.progress.connect(self.ai_progress)
        self.worker.finished.connect(self.job_done)
        self.worker.start()
        self.update_status()
    def job_done(self):
        job=self.worker
        self.stop_job.hide()
        if job.isInterruptionRequested(): job.error='Request stopped.'
        self.worker=None
        self.refresh_models.setEnabled(True)
        if job.route in ('test','chat') and memory_error(job.error):
            failed=job.body['model']
            smaller=[name for name,size in self.models.items() if size<self.models.get(failed,0)]
            if smaller and not job.retry:
                fallback=min(smaller,key=self.models.get)
                note=failed+' ran out of memory. Trying '+fallback+' locally.'
                if job.route=='chat': self.bubble(note)
                body=dict(job.body,model=fallback,options=dict(job.body['options'],num_ctx=2048))
                self.job(job.route,body,retry=True,spoken=job.spoken)
                self.result.setText(note)
                job.deleteLater()
                return
            job.error='Not enough free memory for '+failed+'. Close large apps, or choose a lighter model under Settings → Local AI and click Test response. Offline commands still work.'
            self.result.setText(job.error)
        if job.route in ('test','chat'):
            self.pet.blocked=bool(job.error and not job.isInterruptionRequested())
            if job.retry and not job.error:
                status=self.reason_status
                self.picker.setCurrentIndex(self.picker.findData(job.body['model']))
                self.reason_status=status
                self.result.setText('Switched to '+self.selected+' to fit available memory.')
        if job.route=='scan':
            self.set_models({} if job.error else job.answer,job.error)
        elif job.route=='test':
            elapsed=time.monotonic()-self.started_at
            self.result.setText(job.error or (self.reason_status or 'Local')+f' · Reply in {elapsed:.1f} s · '+job.answer[:65])
        elif job.route=='pull':
            if job.error: self.result.setText(job.error)
            else:
                self.db.set('chat_model',job.body['model'])
                self.ai.setChecked(True)
                job.deleteLater()
                self.scan()
                return
        else:
            if not job.error:
                self.history.extend([('user',self.last_question),('assistant',job.answer)])
                self.history=self.history[-6:]
            self.bubble(job.error or job.answer)
            if not job.error and any(k in job.answer.lower() for k in ['remind','scheduled','alarm','notify you']):
                self.bubble('AI text cannot schedule alerts. Use Remind me, then check the saved time in List.')
            if not self.isVisible() and not (self.pet.pocket.isVisible() and self.pet.pocket.mode=='chat'): self.pet.unread=True
            if job.spoken:
                if self.pet.voice.active:
                    if job.error: self.pet.voice.stop()
                    else: self.pet.voice.speak(job.answer)
            elif not job.error and self.read_aloud.isChecked(): self.pet.voice.speak(job.answer)
        self.think.setEnabled(True)
        self.reasoner.setEnabled(REASONER not in self.models)
        self.reasoner.setText('Qwen3 1.7B installed' if REASONER in self.models else 'Get Qwen3 1.7B · thinking · 1.4 GB')
        for w in (self.picker,self.try_model,self.ai): w.setEnabled(bool(self.selected))
        self.light.setEnabled(LIGHT not in self.models)
        self.light.setText('Qwen 2.5 1.5B installed' if LIGHT in self.models else 'Download lighter Qwen 2.5 1.5B')
        self.download.setEnabled(SMALL not in self.models)
        self.download.setText('Qwen 3.5 4B installed' if SMALL in self.models else 'Download Qwen 3.5 4B  ·  3.3 GB')
        job.deleteLater()
        self.update_status()
        if self.pet.pocket.isVisible(): self.pet.pocket.refresh()

class Alert(QWidget):
    def __init__(self,pet):
        super().__init__(None,FLAGS|Qt.WindowDoesNotAcceptFocus)
        self.pet=pet
        self.ident=None
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedWidth(332)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        card=QFrame()
        card.setObjectName('card')
        layout.addWidget(card)
        v=QVBoxLayout(card)
        v.setContentsMargins(18,18,18,18)
        self.title=label('','tag')
        self.body=label('','title',True)
        self.body.setMaximumWidth(285)
        v.addWidget(self.title)
        v.addWidget(self.body)
        line(v,button('Snooze 10 min',lambda:self.act(True)),button('Got it',lambda:self.act(False),'primary'))
    def act(self,later):
        if self.ident is not None:
            (self.pet.db.snooze if later else self.pet.db.acknowledge)(self.ident,time.time())
        self.hide()
        self.ident=None
        self.pet.panel.refresh()
        self.pet.sync_alert()
    def present(self,r):
        self.ident=r['id']
        self.title.setText(('FOCUS COMPLETE' if r['kind']=='focus' else 'REMINDER')+'    ·    '+stamp(r['due']))
        self.body.setText(r['title'][:205]+('…' if len(r['title'])>205 else ''))
        self.adjustSize()
        rect=self.pet.screen().availableGeometry()
        fit(self,QPoint(rect.right()-self.width()-20,rect.bottom()-self.height()-22),self.pet.screen())
        self.show()
        self.raise_()
        if self.pet.db.get('quiet')!='1': QApplication.beep()

class Pet(QWidget):
    def __init__(self,db):
        super().__init__(None,FLAGS)
        self.db=db
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName('Desktop pet. Click to chat, drag to move, right-click for options.')
        self.setWindowTitle('Nipun Jr.')
        self.shutting_down=False
        self.drag=None
        self.unread=False
        self.focus=None
        self.start=time.monotonic()
        self.touched=self.start
        self.happy=0
        self.load_identity()
        self.voice=Voice(self)
        self.blocked=False
        self.resting=False
        self.mini=db.get('mini')=='1'
        self.outfit=int(db.get('outfit','0'))
        self.still=reduced_motion() or db.get('still')=='1'
        self.roam=db.get('roam')=='1'
        self.goal=None
        self.next_walk=self.start+24
        self.resize_pet(int(db.get('size','1')))
        r=QApplication.primaryScreen().availableGeometry()
        p=QPoint(int(db.get('x',r.right()-self.width()-36)),int(db.get('y',r.bottom()-self.height()-26)))
        screen=QApplication.screenAt(p)
        if screen is None: p=r.bottomRight()-QPoint(self.width()+24,self.height()+22)
        fit(self,p,screen or QApplication.primaryScreen())
        self.anchor=self.x()
        self.panel=Panel(self)
        self.pocket=Pocket(self)
        self.alert=Alert(self)
        self.tray=QSystemTrayIcon(self.face_icon(),self)
        self.tray.setToolTip('Nipun Jr. • Desktop companion')
        self.menu=QMenu()
        self.menu.addMenu(self.panel.petmenu)
        self.menu.addAction('Quick chat    Ctrl+Alt+J',self.quick_chat)
        self.menu.addAction('Activity',lambda:self.pocket.present('activity'))
        self.menu.addAction('Chat',lambda:self.open_panel(0))
        self.menu.addAction('Talk',self.start_talking)
        self.menu.addAction('Tasks and reminders',lambda:self.open_panel(1))
        self.menu.addAction('Notes',lambda:self.open_panel(2))
        self.menu.addAction('Settings',lambda:self.open_panel(3))
        self.menu.addSeparator()
        self.menu.addAction('Give a head scratch',self.pet_me)
        for text,action in [('Wave','wave'),('Walk and return','walk'),('Take a nap','sleep')]:
            self.menu.addAction(text).triggered.connect(lambda checked=False,key=action:self.perform(key))
        self.menu.addAction('Move to corner',self.corner)
        self.menu.addAction('Centre pet',self.recentre)
        if '--check' not in sys.argv and QSystemTrayIcon.isSystemTrayAvailable():
            self.menu.addAction('Hide / show pet',self.toggle_visible)
            self.tray.setContextMenu(self.menu)
            self.tray.activated.connect(self.tray_click)
            self.tray.show()
        self.menu.addAction('Quit',self.quit)
        self.tick=QTimer(self)
        self.tick.timeout.connect(self.animate)
        self.tick.start(66)
        self.clock=QTimer(self)
        self.clock.timeout.connect(self.second)
        self.clock.start(1000)
        QApplication.instance().screenRemoved.connect(lambda _:QTimer.singleShot(400,self.ensure_visible))
        if '--check' in sys.argv: return
        self.show()
        if db.get('welcomed')!='yes' and '--login' not in sys.argv:
            self.open_panel(0)
            db.set('welcomed','yes')
        self.sync_alert()
    def load_identity(self):
        self.sheets=[]
        if '--check' not in sys.argv and (BASE/'personal.zip').is_file():
            try: _,self.sheets=read_look(BASE/'personal.zip')
            except Exception: pass  # Ignore a broken optional pack at startup.
        index=int(self.db.get('avatar','0'))
        if index not in range(3) or (index==2 and not self.sheets):
            index=0
            self.db.set('avatar',index)
        old=self.db.get('pet').strip()
        if old.casefold() in ('pip','nipun jr','nipun jr.'): old=''
        self.look=(index,int(self.db.get('hair','0')),int(self.db.get('beard','0')))
        self.name(self.db.get('name_'+str(index)) or old)
    def name(self,value):
        idx=self.look[0]
        name=value.strip() or default_name(idx)
        self.db.set('name_'+str(idx),name)
        self.db.set('pet',name)
    def face_icon(self):
        if self.look[0]==2: return QIcon(self.sheets[0].copy(0,0,512,512))
        return icon(*self.look)
    def activate_look(self):
        if self.sheets:
            self.panel.outfit.setCurrentIndex(0)
            self.change_look('avatar',2)
            return
        # Explicit user gesture, only the named ZIPs in the standard Downloads directory.
        downloads=QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
        if downloads:
            try:
                paths=[p for p in Path(downloads).glob('Nipun-Jr-Looks*.zip')
                       if re.fullmatch(r'Nipun-Jr-Looks(?: *\(\d+\))?\.zip',p.name,re.I) and not p.is_symlink()]
                for path in sorted(paths,key=lambda p:p.stat().st_mtime,reverse=True):
                    try: self.install_look(path)
                    except (OSError,zipfile.BadZipFile,RuntimeError,KeyError,ValueError): continue
                    return
            except OSError: pass
        self.import_look()
    def import_look(self):
        path,_=QFileDialog.getOpenFileName(self.panel if self.panel.isVisible() else self,
            'Choose an animated look pack',QStandardPaths.writableLocation(QStandardPaths.DownloadLocation),'Look pack (*.zip)')
        if not path: return
        if self.sheets and QMessageBox.question(self,'My look','Replace the saved look? Keep the original ZIP to switch back.')!=QMessageBox.Yes: return
        try: self.install_look(path)
        except Exception:
            QMessageBox.warning(self,'My look','Could not open or save this look. Choose the original look ZIP and check that you have free space.')
    def install_look(self,path):
        data,frames=read_look(path)
        updates.write_atomic(BASE/'personal.zip',data)
        self.sheets=frames
        self.panel.outfit.setCurrentIndex(0)
        self.change_look('avatar',2)
    def change_look(self,key,value):
        if value<0 or value>2 or (key=='avatar' and value==2 and not self.sheets): return
        self.db.set(key,value)
        self.look=tuple(int(self.db.get(n,'0')) for n in ('avatar','hair','beard'))
        if key=='avatar':
            self.name(self.db.get('name_'+str(value)))
            self.panel.pname.setText(self.db.get('pet'))
            self.set_mini(False)
            self.panel.bubble('Switched to '+self.db.get('pet')+' · '+LOOKS[value]+'.')
        if key!='avatar': self.panel.sync_looks()
        face=self.face_icon()
        self.panel.face.setPixmap(face.pixmap(50,48))
        self.tray.setIcon(face)
        self.panel.refresh()
        self.touched=time.monotonic()
        self.resting=False
        self.happy=0
        self.update()
    def set_mini(self,on):
        self.mini=on
        self.db.set('mini',int(on))
        self.panel.sync_looks()
        self.change_size(int(self.db.get('size','1')))
        if self.pocket.isVisible(): self.pocket.hide()
    def corner(self):
        rect=self.screen().availableGeometry()
        self.move(rect.right()-self.width()-10,rect.bottom()-self.height()-6)
        self.save_spot()
        self.show()
        if self.panel.isVisible(): self.open_panel(self.panel.stack.currentIndex())
    def start_talking(self):
        self.open_panel(0)
        if not self.voice.active: self.voice.toggle()
    def quick_chat(self):
        self.show()
        self.ensure_visible()
        self.panel.hide()
        self.unread=False
        self.pocket.present('chat')
    def state(self):
        if self.alert.isVisible() or getattr(self.panel,'picker_dialog',None) and self.panel.picker_dialog.isVisible():
            return 'Needs input'
        if self.blocked: return 'Blocked'
        if self.unread: return 'Ready'
        if self.panel.worker or self.panel.github_job: return 'Running'
        if self.focus: return 'Focus'
        return 'Idle'
    def walk(self):
        if self.still or self.mini or self.focus or self.panel.worker or self.alert.isVisible(): return False
        r=self.screen().availableGeometry()
        self.returning=False
        self.goal=self.anchor+(96 if self.anchor<r.center().x() else -96)
        self.goal=min(max(self.goal,r.left()),r.right()-self.width()+1)
        self.next_walk=time.monotonic()+random.randint(55,110)
        self.happy=0
        self.resting=False
        return True
    def perform(self,action):
        self.show()
        self.goal=None
        self.resting=False
        self.happy=0
        self.touched=time.monotonic()
        if action=='walk':
            if not self.walk(): return 'Walking pauses during focus, alerts, AI work, Mini or reduced motion.'
            return 'A short walk, then back to my spot.'
        if action=='sleep':
            self.resting=True
            return 'Taking a nap. Hover over me to wake me up.'
        self.pet_me()
        return 'Hey there!' if action=='wave' else 'I’m here.'
    def pet_command(self,s):
        cmd=addressed(s,self.db.get('pet')).casefold().strip(' !?.')
        if cmd=='/pet':
            self.toggle_visible()
        elif cmd=='/pets':
            self.panel.petmenu.popup(QCursor.pos())
        elif cmd in ('/mini','/corner'):
            if cmd=='/corner': self.corner()
            else: self.set_mini(not self.mini)
        elif cmd.lstrip('/') in ('wave','sleep','wake up','walk','take a walk','go for a walk','take a nap','wake'):
            action=cmd.lstrip('/')
            if 'walk' in action: action='walk'
            if 'nap' in action: action='sleep'
            self.panel.bubble(s,True)
            self.panel.bubble(self.perform(action))
        else: return False
        return True
    def hover(self):
        if (self.isVisible() and self.underMouse() and self.drag is None and
            not any(w.isVisible() for w in (self.panel,self.menu,self.alert,self.pocket))):
            self.pocket.present('hover')
    def pose(self,now):
        if self.alert.isVisible(): return 'joy'
        if self.voice.target is not None: return 'focus'
        if self.panel.worker: return 'busy'
        if self.goal is not None or self.drag is not None: return 'walk'
        if self.happy>now: return 'joy'
        if self.focus: return 'focus'
        if self.resting or (now-self.touched>90 and not self.panel.isVisible() and not self.pocket.isVisible()): return 'sleep'
        return 'idle'
    def paint_look(self,p,mood,t):
        i=MOODS.index(mood)
        alt={'idle':t%6.4<.14,'joy':t%.42<.21,'focus':t%4<.52,
             'sleep':t%5<1.65,'busy':t%1.7<.18,'walk':t%.4<.2}[mood]
        pm=self.sheets[int(alt and not self.still and len(self.sheets)>1)]
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        if mood=='walk' and self.goal is not None and self.goal>self.x():
            p.translate(160,0)
            p.scale(-1,1)
        p.drawPixmap(QRectF(3,0,154,154),pm,QRectF(512*(i%3),512*(i//3),512,512))
    def change_outfit(self,index):
        self.outfit=index
        self.db.set('outfit',index)
        self.update()
    def tray_click(self,why):
        if why==QSystemTrayIcon.Trigger: self.open_panel(0)
    def summon(self):
        # Place the pet and its panel together, even after undocking a display.
        r=QApplication.primaryScreen().availableGeometry()
        self.goal=None
        self.showNormal()
        self.panel.showNormal()
        if self.db.get('x') and r.contains(QPoint(int(self.db.get('x')),int(self.db.get('y','0')))):
            fit(self,QPoint(int(self.db.get('x')),int(self.db.get('y','0'))),QApplication.primaryScreen())
        else:
            self.move(r.center().x()-self.width()//2,r.bottom()-self.height()-12)
        self.anchor=self.x()
        self.raise_()
        self.open_panel(0)
        self.panel.activateWindow()
        self.panel.entry.setFocus()
    def ensure_visible(self):
        if not QApplication.screenAt(self.geometry().center()): self.recentre()
        else: fit(self,self.pos(),self.screen())
    def recentre(self):
        self.goal=None
        self.show()
        self.move(QApplication.primaryScreen().availableGeometry().center()-self.rect().center())
        self.save_spot()
        if self.panel.isVisible(): self.open_panel(self.panel.stack.currentIndex())
    def toggle_visible(self):
        if self.isVisible(): self.pocket.hide(); self.panel.hide(); self.hide()
        else: self.show(); self.ensure_visible()
    def resize_pet(self,n):
        if self.mini:
            self.setFixedSize(50,32)
            return
        width=([68,90,136] if self.look[0]==2 else [85,122,164])[n]
        self.setFixedSize(width,round(width*154/160))
    def change_size(self,n):
        self.db.set('size',n)
        foot=self.geometry().bottomRight()
        self.resize_pet(n)
        self.move(self.pos()+foot-self.geometry().bottomRight())
        self.ensure_visible()
        self.save_spot()
    def save_spot(self):
        self.anchor=self.x()
        self.goal=None
        self.db.set('x',self.x())
        self.db.set('y',self.y())
    def check_focus(self):
        f=self.db.items('focus')
        self.focus=f[0]['due'] if f else None
    def pet_me(self):
        self.touched=time.monotonic()
        self.resting=False
        self.happy=self.touched+1.35
    def sync_alert(self):
        due=self.db.due(time.time())
        if not due:
            self.alert.hide()
            self.alert.ident=None
        elif self.alert.ident!=due[0]['id'] or not self.alert.isVisible():
            self.alert.present(due[0])
            self.pet_me()
    def second(self):
        self.sync_alert()
        marker=BASE/'show.request'
        if marker.exists():
            try: marker.unlink()
            except OSError: pass
            else:
                self.summon()
        self.panel.update_status()
        if self.pocket.isVisible(): self.pocket.refresh()
        if self.focus and time.time()>=self.focus: self.focus=None
    def open_panel(self,i=0):
        self.show()
        self.unread=False
        self.pocket.hide()
        self.resting=False
        self.touched=time.monotonic()
        self.goal=None
        pt=QPoint(self.x()+self.width()//2-self.panel.width()//2,self.y()-self.panel.height()-4)
        if pt.y()<self.screen().availableGeometry().top():
            pt.setY(self.y()+self.height()+3)
            if pt.y()+self.panel.height()>self.screen().availableGeometry().bottom():
                pt.setX(self.x()-self.panel.width()-4 if self.x()>self.screen().availableGeometry().center().x() else self.x()+self.width()+4)
                pt.setY(self.y()-self.panel.height()//2)
        fit(self.panel,pt,self.screen())
        self.panel.show()
        self.panel.raise_()
        self.panel.activateWindow()
        self.panel.tab(i)
    def mousePressEvent(self,e):
        self.touched=time.monotonic()
        self.goal=None
        self.pocket.hide()
        if e.button()==Qt.RightButton:
            self.menu.popup(e.globalPosition().toPoint())
        elif e.button()==Qt.LeftButton:
            self.drag=e.globalPosition().toPoint()-self.pos()
            self.dragstart=self.pos()
            self.moved=False
    def mouseMoveEvent(self,e):
        if self.drag is None: return
        p=e.globalPosition().toPoint()
        if self.moved or (p-self.drag-self.dragstart).manhattanLength()>4:
            self.moved=True
            self.panel.hide()
            fit(self,p-self.drag,QApplication.screenAt(p) or self.screen())
    def mouseReleaseEvent(self,e):
        if self.drag is None: return
        self.drag=None
        if self.moved: self.save_spot()
        elif self.panel.isVisible(): self.panel.hide()
        elif self.mini: self.quick_chat()
        else: self.open_panel()
    def enterEvent(self,e):
        self.touched=time.monotonic()
        self.resting=False
        self.goal=None
        QTimer.singleShot(480,self,self.hover)
    def animate(self):
        if self.pocket.isVisible() and self.pocket.mode=='hover':
            if not (self.geometry().adjusted(-5,-6,5,6).contains(QCursor.pos()) or
                    self.pocket.geometry().adjusted(-4,-6,4,6).contains(QCursor.pos())):
                self.pocket.hide()
        if not self.isVisible(): return
        now=time.monotonic()
        if self.roam and not (self.still or self.mini or self.panel.isVisible() or self.pocket.isVisible()
            or self.drag is not None or self.underMouse() or self.menu.isVisible() or self.resting):
            if now>self.next_walk and self.goal is None: self.walk()
        if self.goal is not None:
            if self.focus or self.still or self.alert.isVisible() or self.panel.worker: self.goal=None
            else:
                dist=self.goal-self.x()
                self.move(self.x()+max(-3,min(3,dist)),self.y())
                if abs(dist)<=3:
                    self.goal=None if self.returning else self.anchor
                    self.returning=True
        self.update()
    def closeEvent(self,event):
        if self.shutting_down:
            event.accept()
            return
        event.ignore()
        if self.tray.isVisible():
            self.panel.hide()
            self.hide()
        else:
            self.quit()
    def paintEvent(self,event):
        now=time.monotonic()
        pos=QCursor.pos()-self.geometry().center()
        clamp=lambda x:max(-1,min(1,x/240))
        mood=self.pose(now)
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.mini:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor('#514970'))
            p.drawRoundedRect(1,1,48,30,14,14)
            p.setPen(Qt.white)
            p.drawText(self.rect(),Qt.AlignCenter,'•••')
        else:
            p.scale(self.width()/160,self.height()/154)
            if self.look[0]==2:
                self.paint_look(p,MOODS[self.outfit-1] if self.outfit else mood,now-self.start)
            elif self.still: draw(p,.8,mood,0,0,*self.look)
            else: draw(p,now-self.start,mood,clamp(pos.x()),clamp(pos.y()),*self.look)
        state=self.state()
        if state in ('Ready','Blocked','Needs input','Running'):
            if self.mini: p.scale(.32,.24)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor({'Blocked':'#b53d47','Running':'#568477','Needs input':'#cd8927'}.get(state,'#6552BD')))
            p.drawEllipse(124,12,22,22)
            p.setBrush(QColor('#FFFFFF'))
            p.drawEllipse(131,19,8,8)
        p.end()
    def quit(self):
        if self.panel.github_job:
            self.panel.github_job.finished.connect(self.quit)
            return
        if self.panel.worker:
            if QMessageBox.question(self.panel,'Nipun Jr.','Stop the local AI request and quit?')==QMessageBox.Yes:
                self.panel.worker.cancel()
                self.panel.worker.finished.connect(self.quit)
            return
        self.shutting_down=True
        self.voice.stop()
        self.tick.stop()
        self.clock.stop()
        self.panel.daily.stop()
        self.tray.hide()
        QApplication.exit(updates.REOPEN if self.panel.restart else 0)

def main():
    app=QApplication(sys.argv)
    app.setApplicationName('Nipun Jr.')
    app.setQuitOnLastWindowClosed(False)
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    app.setWindowIcon(icon())
    if '--check' in sys.argv:
        db=Store(':memory:')
        if len(sys.argv)>2 and sys.argv[2]!=updates.VERSION: return 2
        assert db.command('task test')[0].startswith('Added')
        # Check the actual widget constructors and avatar renderer, offline.
        db.set('welcomed','yes')
        pet=Pet(db)
        pet.hide()
        pet.grab()
        pet.panel.grab()
        pet.tick.stop()
        pet.clock.stop()
        pet.panel.daily.stop()
        db.db.close()
        return 0
    lock=QLockFile(str(BASE/'instance.lock'))
    lock.setStaleLockTime(0)
    if not lock.tryLock(900):
        if '--install' not in sys.argv:
            marker=BASE/'show.request'
            marker.touch()
            for _ in range(40):
                if not marker.exists(): return 0
                time.sleep(.1)
            if lock.tryLock(200):
                marker.unlink(missing_ok=True)
            else:
                startup_message('Another copy is running but did not respond. Save your work, restart Windows, then open Nipun Jr from Start.')
                return 0
        else:
            (BASE/'show.request').touch()
            QMessageBox.information(None,'Nipun Jr.','Junior is running. Right-click the character and choose Quit before reinstalling.')
            return 1
    if '--install' in sys.argv:
        try:
            dest=BASE/'app'
            dest.mkdir(parents=True,exist_ok=True)
            target=dest/updates.APP
            if target.exists() and target.read_bytes()!=PROGRAM.read_bytes():
                updates.write_atomic(BASE/updates.PREVIOUS,target.read_bytes())
            if not icon().pixmap(160,160).save(str(dest/'pip.ico'),'ICO'):
                raise RuntimeError('Could not create Start menu icon')
            updates.write_atomic(target,PROGRAM.read_bytes())
            return 0
        finally: lock.unlock()
    db=Store(BASE/'pip.sqlite3')
    pet=Pet(db)
    keys=Shortcuts(pet)
    app.aboutToQuit.connect(keys.release)
    def ready():
        if '--login' not in sys.argv:
            pet.summon()
        if pet.isVisible() and ('--login' in sys.argv or pet.panel.isVisible()):
            updates.acknowledge_launch(BASE)
        pet.panel.scan()
    QTimer.singleShot(100,pet,ready)
    if db.get('intro13')!='seen' and '--login' not in sys.argv:
        db.set('intro13','seen')
        pet.open_panel(0)
        pet.panel.bubble('Look for the saved time in List. If an old task needs an alert, click Remind beside it.')
    if PROGRAM==BASE/'app'/updates.APP: QTimer.singleShot(4500,pet.panel,pet.panel.check_daily)
    code=app.exec()
    db.db.close()
    lock.unlock()
    return code

if __name__=='__main__':
    try: sys.exit(main())
    except Exception:
        (BASE/'error.log').write_text(traceback.format_exc(),encoding='utf-8')
        if WIN and '--session' not in sys.argv and '--check' not in sys.argv:
            startup_message('Junior could not start. See '+str(BASE/'error.log'))
        raise
