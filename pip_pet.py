"""Pip desktop companion. Run with Python 3.10+ and PySide6 Essentials."""
import sys, os, time, random, math, subprocess, traceback, socket
from pathlib import Path
import sqlite3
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
from core import addressed, reminder_request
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
        self.face.setPixmap(icon(*self.pet.look).pixmap(50,48))
        self.title=label('','name')
        self.status=label('','fine')
        self.head=QWidget()
        h=QVBoxLayout(self.head)
        h.setContentsMargins(3,0,0,0)
        h.setSpacing(0)
        h.addWidget(self.title)
        h.addWidget(self.status)
        line(v,self.face,self.head,None,button('×',self.hide,'flat','Close panel · Esc')).itemAt(3).widget().setStyleSheet('font-size:24px;')
        self.tabs=[]
        nav=QHBoxLayout()
        nav.setSpacing(5)
        v.addLayout(nav)
        for i,title in enumerate(['Chat','List','Notes','Settings']):
            b=button(title,lambda i=i:self.tab(i))
            b.setCheckable(True)
            nav.addWidget(b,1)
            self.tabs.append(b)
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
    def welcome(self):
        self.bubble('Hey '+self.db.get('owner','friend')+'! I’m '+self.db.get('pet','Nipun Jr')+'. Drag me anywhere. Click me when you need a hand.')
        if self.db.items('task') or self.db.items('alarm'):
            self.bubble(self.db.brief())
            return
        self.bubble('Try “remind me in 30 seconds to stretch”, or tap Remind me and choose a time.')
        if not self.ai.isChecked(): self.bubble('My commands work offline. For free-form chat, enable local AI in Settings.')
    def bubble(self,s,mine=False):
        w=label(s,'me' if mine else 'them',True)
        w.setTextInteractionFlags(Qt.TextSelectableByMouse)
        w.ensurePolished()
        width=min(310,max(64,max((w.fontMetrics().horizontalAdvance(a) for a in s.splitlines()),default=0)+30))
        w.setFixedWidth(width)
        w.setFixedHeight(max(w.heightForWidth(width),45))
        self.talk.addWidget(w,0,Qt.AlignRight if mine else Qt.AlignLeft)
        if self.talk.count()>80: self.talk.takeAt(0).widget().deleteLater()
        self.bottom()
    def bottom(self):
        bar=self.chats.verticalScrollBar()
        QTimer.singleShot(40,bar,lambda:bar.setValue(bar.maximum()))
    def tab(self,i):
        self.stack.setCurrentIndex(i)
        for j,b in enumerate(self.tabs): b.setChecked(i==j)
        self.quick.setVisible(i==0)
        self.editor.setVisible(i!=3)
        self.entry.setPlaceholderText(['Type a command or chat…','Add a task or type “remind me …”','Save a new note…',''][i])
        if i==0: self.bottom()
        self.refresh()
        if i!=3: self.entry.setFocus()
    def refresh(self):
        self.title.setText(self.db.get('pet','Nipun Jr')[:14])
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
        if self.worker: value={'pull':'Downloading…','scan':'Checking Ollama…'}.get(self.worker.route,'Thinking…')
        elif self.pet.focus:
            left=max(0,math.ceil(self.pet.focus-time.time()))
            value='Focus   %02d:%02d'%divmod(left,60)
        elif self.ai.isChecked() and self.selected: value='Local  ·  '+self.selected[:25]
        else: value='Offline commands'
        self.status.setText(value)
    def remove(self,idx):
        if QMessageBox.question(self,'Remove','Remove this item from Pip?')==QMessageBox.Yes:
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
    def submit(self,s,i=0):
        if len(s)>4500:
            self.entry.setPlainText(s)
            QMessageBox.information(self,'Long message','Keep messages under 4,500 characters.')
            return
        try: answer,action=self.db.command(s)
        except sqlite3.Error:
            self.entry.setPlainText(s)
            self.bubble('Could not verify the save. Check List before trying again.')
            self.tab(0)
            return
        if action and action[0]=='pick':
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
            self.pet.pet_me()
        elif self.worker:
            self.bubble('I’m still busy. Please resend that once I’m done.')
        elif self.ai.isChecked() and self.selected:
            self.last_question=s
            self.job('chat',chat_body(self.db,self.history,s,self.selected))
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
            self.update_msg.setText('Update unavailable. Pip can still work offline. '+job.error)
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
        for n,cap,choices in [('avatar','Companion',['Nipun Jr.','Pip · red panda']),('hair','Hair',['Swept','Short','Wavy']),('beard','Facial hair',['Clean shaven','Moustache','Short beard'])]:
            field=QComboBox()
            field.addItems(choices)
            field.setCurrentIndex(int(self.db.get(n,'0')))
            field.currentIndexChanged.connect(lambda value,key=n:self.pet.change_look(key,value))
            line(opt,label(cap),None,field)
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
        for k,cap in [('roam','Wander near my chosen spot'),('quiet','Silent reminders')]:
            check=checkbox(cap,self.db.get(k)=='1')
            check.toggled.connect(lambda on,key=k:self.option(key,on))
            opt.addWidget(check)
        size=QComboBox()
        size.addItems(['Small','Medium','Large'])
        size.setCurrentIndex(int(self.db.get('size','1')))
        size.currentIndexChanged.connect(self.pet.change_size)
        line(opt,label('Pet size'),None,size)
        opt.addWidget(label('YOUR DATA','tag'))
        opt.addWidget(label('Only profile, settings and list items are saved by Pip. Chat clears on exit. Back up pip.sqlite3 while Pip is closed.','fine',True))
        opt.addWidget(button('Save a backup…',self.backup))
        line(opt,button('Open data folder',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(BASE)))),button('Clear chat',self.reset_chat))
        opt.addWidget(button('Quit desktop pet',self.pet.quit,'flat'))
    def scan(self):
        self.job('scan',{})
    def set_models(self,models,error=''):
        self.models=models
        self.selected=choose_model(models,self.db.get('chat_model'))
        self.picker.blockSignals(True)
        self.picker.clear()
        for name,size in sorted(models.items()):
            self.picker.addItem(f'{name}   ·   {size/1e9:.1f} GB',name)
        if not models: self.picker.addItem('No local model')
        else: self.picker.setCurrentIndex(self.picker.findData(self.selected))
        self.picker.blockSignals(False)
        self.result.setText(error or (self.describe() if models else EMPTY))
        self.update_status()
    def describe(self):
        count=len(self.models)
        note=' Large model. Test its speed before relying on it.' if self.models.get(self.selected,0)>10_000_000_000 else ''
        return f'{count} local model'+('s' if count!=1 else '')+' found.'+note
    def change_model(self,index):
        name=self.picker.itemData(index)
        if name in self.models:
            self.selected=name
            self.db.set('chat_model',name)
            self.result.setText(self.describe())
            self.update_status()
    def probe(self):
        if self.selected:
            self.job('test',{'model':self.selected,'stream':False,'keep_alive':'2m',
                     'options':{'num_ctx':4096,'num_predict':128},
                     'messages':[{'role':'user','content':'Reply with just the word Ready.'}]})
    def backup(self):
        import datetime
        path,_=QFileDialog.getSaveFileName(self,'Save a new backup',str(Path.home()/('Pip-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.sqlite3')),'SQLite (*.sqlite3)',options=QFileDialog.DontConfirmOverwrite)
        if not path: return
        try: self.db.backup(path)
        except Exception as exc:
            QMessageBox.warning(self,'Could not back up',str(exc))
            return
        QMessageBox.information(self,'Backup saved','Keep the backup somewhere private. It includes your notes, settings, tasks and reminders.')
    def reset_chat(self):
        if self.worker: return QMessageBox.information(self,'Pip','Please wait for the current job to finish.')
        clear(self.talk)
        self.history.clear()
        self.tab(0)
        self.welcome()
    def option(self,k,on):
        self.db.set(k,int(on))
        if k=='roam': self.pet.roam=on
        self.update_status()
    def autorun(self,val):
        try: startup(val)
        except OSError:
            self.auto.blockSignals(True)
            self.auto.setChecked(not val)
            self.auto.blockSignals(False)
            QMessageBox.warning(self,'Windows','Windows did not allow Pip to change the sign-in setting.')
    def save_profile(self):
        self.db.set('pet',self.pname.text().strip() or 'Nipun Jr')
        self.db.set('owner',self.owner.text().strip() or 'friend')
        self.db.set('about',self.about.toPlainText().strip()[:900])
        self.tab(0)
        self.bubble('Saved. It’s you and me, '+self.db.get('owner')+'.')
        self.pet.pet_me()
    def job(self,route,body):
        if self.worker: return
        self.started_at=time.monotonic()
        self.worker=Worker(route,body)
        self.stop_job.show()
        for w in (self.download,self.picker,self.refresh_models,self.try_model,self.ai): w.setEnabled(False)
        if route=='scan': self.result.setText('Checking local Ollama…')
        if route=='test': self.result.setText('Loading the model and testing a short reply…')
        if route=='pull': self.result.setText('Connecting to Ollama…')
        self.worker.progress.connect(self.result.setText)
        self.worker.finished.connect(self.job_done)
        self.worker.start()
        self.update_status()
    def job_done(self):
        job=self.worker
        self.stop_job.hide()
        if job.isInterruptionRequested(): job.error='Request stopped.'
        self.worker=None
        self.refresh_models.setEnabled(True)
        if job.route=='scan':
            self.set_models({} if job.error else job.answer,job.error)
        elif job.route=='test':
            elapsed=time.monotonic()-self.started_at
            self.result.setText(job.error or f'Reply in {elapsed:.1f} s including load time · '+job.answer[:65])
        elif job.route=='pull':
            if job.error: self.result.setText(job.error)
            else:
                self.db.set('chat_model',SMALL)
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
            if not self.isVisible(): self.pet.unread=True
        for w in (self.picker,self.try_model,self.ai): w.setEnabled(bool(self.selected))
        self.download.setEnabled(SMALL not in self.models)
        self.download.setText('Qwen 3.5 4B installed' if SMALL in self.models else 'Download Qwen 3.5 4B  ·  3.3 GB')
        job.deleteLater()
        self.update_status()
        self.pet.pet_me()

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
        self.setToolTip('Click to chat • Drag to move • Right-click for options')
        self.setWindowTitle('Nipun Jr.')
        self.shutting_down=False
        self.drag=None
        self.unread=False
        self.focus=None
        self.start=time.monotonic()
        self.touched=self.start
        self.happy=0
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
        self.look=tuple(int(db.get(n,'0')) for n in ('avatar','hair','beard'))
        self.panel=Panel(self)
        self.alert=Alert(self)
        self.tray=QSystemTrayIcon(icon(*self.look),self)
        self.tray.setToolTip('Nipun Jr. • Desktop companion')
        self.menu=QMenu()
        self.menu.addAction('Chat',lambda:self.open_panel(0))
        self.menu.addAction('Tasks and reminders',lambda:self.open_panel(1))
        self.menu.addAction('Notes',lambda:self.open_panel(2))
        self.menu.addAction('Settings',lambda:self.open_panel(3))
        self.menu.addSeparator()
        self.menu.addAction('Give a head scratch',self.pet_me)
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
    def change_look(self,key,value):
        self.db.set(key,value)
        self.look=tuple(int(self.db.get(n,'0')) for n in ('avatar','hair','beard'))
        face=icon(*self.look)
        self.panel.face.setPixmap(face.pixmap(50,48))
        self.tray.setIcon(face)
        self.pet_me()
        self.update()
    def tray_click(self,why):
        if why==QSystemTrayIcon.Trigger: self.open_panel(0)
    def summon(self):
        # Place the pet and its panel together, even after undocking a display.
        r=QApplication.primaryScreen().availableGeometry()
        self.goal=None
        self.showNormal()
        self.panel.showNormal()
        self.anchor=r.center().x()-self.width()//2
        self.move(self.anchor,r.bottom()-self.height()-12)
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
        if self.isVisible(): self.panel.hide(); self.hide()
        else: self.show(); self.ensure_visible()
    def resize_pet(self,n):
        width=[85,122,164][n]
        self.setFixedSize(width,round(width*154/160))
    def change_size(self,n):
        self.db.set('size',n)
        self.resize_pet(n)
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
        if self.focus and time.time()>=self.focus: self.focus=None
    def open_panel(self,i=0):
        self.show()
        self.unread=False
        self.pet_me()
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
        elif self.panel.isVisible(): self.panel.hide();self.pet_me()
        else: self.open_panel()
    def enterEvent(self,e):
        self.touched=time.monotonic()
        self.goal=None
    def animate(self):
        if not self.isVisible(): return
        now=time.monotonic()
        if self.roam and not (self.panel.isVisible() or self.drag is not None or self.underMouse() or self.focus or self.menu.isVisible()):
            if now>self.next_walk:
                r=self.screen().availableGeometry()
                self.goal=max(r.left(),min(r.right()-self.width(),self.anchor+random.randint(-155,155)))
                self.next_walk=now+random.randint(30,75)
            if self.goal is not None:
                dist=self.goal-self.x()
                self.move(self.x()+max(-3,min(3,dist)),self.y())
                if abs(dist)<=3: self.goal=None
        else: self.goal=None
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
        mood=('joy' if self.happy>now else 'busy' if self.panel.worker else 'focus' if self.focus else
              'walk' if self.goal is not None else 'sleep' if now-self.touched>70 and not self.panel.isVisible() else 'idle')
        p=QPainter(self)
        p.scale(self.width()/160,self.height()/154)
        draw(p,now-self.start,mood,clamp(pos.x()),clamp(pos.y()),*self.look)
        if self.unread:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor('#6552BD'))
            p.drawEllipse(124,12,22,22)
            p.setBrush(QColor('#FFFFFF'))
            p.drawEllipse(131,19,8,8)
        p.end()
    def quit(self):
        if self.panel.github_job:
            self.panel.github_job.finished.connect(self.quit)
            return
        if self.panel.worker:
            if QMessageBox.question(self.panel,'Pip','Stop the local AI request and quit?')==QMessageBox.Yes:
                self.panel.worker.cancel()
                self.panel.worker.finished.connect(self.quit)
            return
        self.shutting_down=True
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
