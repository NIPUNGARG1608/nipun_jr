import json, os, sys, time, unittest, tempfile, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from datetime import datetime, timedelta
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import *
import pip_pet as ui
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
from unittest.mock import patch

class Logic(unittest.TestCase):
    def setUp(self):
        self.db=Store(':memory:')
        self.now=datetime(2026,12,29,10,15).timestamp()
    def tearDown(self): self.db.db.close()
    def send(self,x): return self.db.command(x,self.now)[0]
    def test_dates(self):
        for phrase,delay in [('in 2 hours to call',7200),('to call in 5 minutes',300),('at 11 am to call',2700),
            ('to call tomorrow at 7 pm',117900),('tomorrow at 7 pm to call',117900),
            ('2026-12-30 19:00 call',117900),('at 9:15 am call',82800),('in 1s call',1)]:
            with self.subTest(phrase=phrase):
                self.assertEqual(parse_alarm(phrase,self.now),(self.now+delay,'call',False))
    def test_invalid(self):
        for s in ['in -1 min to go','today at 7 am to go','at 26:00 to go','at 9:99 to go','in 0s to go','at 13pm to go','2026-02-30 08:00 go','when I get home']:
            self.assertIn('didn’t set',self.send('remind me '+s))
        self.assertFalse(self.db.items())
    def test_daily(self):
        self.send('remind me daily at 8:30 am to check slides')
        a=self.db.items()[0]
        self.assertEqual(datetime.fromtimestamp(a['due']),datetime(2026,12,30,8,30))
        later=a['due']+86400*5+800
        self.db.snooze(a['id'],later)
        self.assertEqual(len(self.db.items()),2)
        self.assertEqual(self.db.items()[0]['due'],later+600)
        self.assertEqual(self.db.items()[1]['due'],a['due']+86400*6)
        self.assertFalse(self.db.due(later))
        self.assertEqual(len(self.db.due(later+610)),1)
    def test_relaunch(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.sqlite3'
            db=Store(path)
            db.set('owner','A')
            db.command('remind me in 1 min to check slides',self.now)
            db.command('remember My reel hook',self.now)
            db.command('task Write a case deck',self.now)
            db.db.close()
            db=Store(path)
            self.assertEqual(db.get('owner'),'A')
            self.assertIn('My reel hook',db.command('recall reel')[0])
            self.assertIn('case deck',db.brief())
            self.assertEqual(len(db.due(self.now+300)),1)
            db.acknowledge(1,self.now+300)
            self.assertFalse(db.due(self.now+400))
            db.db.close()
    def test_backup(self):
        self.send('remember project name')
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'backup.sqlite3'
            self.db.backup(p)
            with self.assertRaises(FileExistsError): self.db.backup(p)
            copied=Store(p)
            self.assertEqual(copied.items()[0]['title'],'project name')
            copied.db.close()
    def test_focus(self):
        self.send('focus 25 on practice')
        self.assertEqual(len(self.db.due(self.now+1500)),1)
        self.assertIn('already',self.send('focus 15'))
        self.send('stop focus')
        self.assertFalse(self.db.items())
    def test_finish(self):
        self.send('task do this')
        self.send('remember next thing')
        self.assertIn('couldn’t',self.send('done 2'))
        self.assertIn('Done',self.send('done #1'))
        self.assertNotIn('do this',self.send('today'))
        self.assertIn('next thing',self.send('recall'))
    def test_open(self):
        self.assertEqual(self.db.command('open calculator')[1],('app','calc.exe'))
        self.assertIsNone(self.db.command('open calculator & test')[1])
        self.assertIsNone(self.db.command('open arbitrary.exe')[1])
        self.assertEqual(self.db.command('open gmail')[1],('url',SITES['gmail']))
        self.assertIn('two+words',self.db.command('search for two words')[1][1])
    def test_model_input(self):
        self.send('remember I like concise feedback')
        body=chat_body(self.db,[('user','x')]*10,'help me')
        self.assertEqual(len(body['messages']),8)
        self.assertIn('concise feedback',body['messages'][0]['content'])
        self.assertEqual(body['messages'][-1]['content'],'help me')
    def test_http(self):
        class Mock(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_POST(self):
                self.rfile.read(int(self.headers['Content-Length']))
                self.send_response(200)
                self.end_headers()
                if self.path=='/api/chat': self.wfile.write(b'{"message":{"content":"model text"}}')
                else: self.wfile.write(b'{"total":100,"completed":20}\n{"status":"success"}\n')
        with HTTPServer(('127.0.0.1',0),Mock) as server:
            th=threading.Thread(target=server.serve_forever,daemon=True)
            th.start()
            logs=[]
            try:
                self.assertEqual(ollama('chat',{},port=server.server_port),'model text')
                self.assertEqual(ollama('pull',{},logs.append,server.server_port),'Ready')
                self.assertIn('20%',logs[0])
            finally: server.shutdown();th.join()

class Desktop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=ui.QApplication.instance() or ui.QApplication([])
        cls.app.setStyle('Fusion')
        cls.app.setStyleSheet(ui.STYLE)
    def setUp(self):
        self.db=Store(':memory:')
        self.pet=ui.Pet(self.db)
        self.panel=self.pet.panel
        QTest.qWait(90)
    def tearDown(self):
        self.pet.tick.stop()
        self.pet.clock.stop()
        self.pet.tray.hide()
        for w in [self.pet,self.panel,self.pet.alert]:
            w.hide()
            w.deleteLater()
        QTest.qWait(50)
        self.db.db.close()
    def test_pet(self):
        self.assertTrue(self.panel.isVisible())
        QTest.mouseClick(self.pet,Qt.LeftButton)
        self.assertFalse(self.panel.isVisible())
        QTest.mouseClick(self.pet,Qt.LeftButton)
        self.assertTrue(self.panel.isVisible())
        self.pet.change_size(2)
        self.assertEqual(self.pet.width(),164)
        self.panel.pname.setText('Chai')
        self.panel.save_profile()
        self.assertEqual(self.db.get('pet'),'Chai')
        self.panel.entry.setPlainText('Chai, task Test the deck')
        QTest.keyClick(self.panel.entry,Qt.Key_Return)
        self.assertEqual(self.db.items()[0]['title'],'Test the deck')
        QTest.mouseClick(self.panel.tabs[2],Qt.LeftButton)
        self.panel.entry.setPlainText('Reel hook')
        QTest.keyClick(self.panel.entry,Qt.Key_Return)
        self.assertEqual(self.db.items('note')[0]['title'],'Reel hook')
        self.panel.tab(1)
        self.panel.complete(1)
        self.assertFalse(self.db.items('task'))
    def test_popup(self):
        self.panel.submit('remind me in 1 second to test the alert')
        QTest.qWait(2110)
        self.assertTrue(self.pet.alert.isVisible())
        self.pet.alert.act(True)
        self.assertFalse(self.pet.alert.isVisible())
        self.assertAlmostEqual(self.db.items()[0]['due'],time.time()+600,delta=2)
        self.db.add('alarm','Test again',time.time()-2)
        self.pet.second()
        self.pet.alert.act(False)
        self.assertFalse(self.db.due(time.time()))
    def test_chat(self):
        self.panel.set_models({MODEL:1_900_000_000})
        with patch.object(ui,'local_reply',return_value='open calculator'):
            self.panel.ai.setChecked(True)
            self.panel.submit('give me an idea')
            QTest.qWait(250)
            self.assertFalse(self.panel.worker)
            self.assertEqual(self.panel.history[-1],('assistant','open calculator'))
            self.assertFalse(self.db.items())
    def test_layout(self):
        p=self.panel
        p.bubble('A note about the weather. '*60)
        QTest.qWait(100)
        b=p.talk.itemAt(p.talk.count()-1).widget()
        self.assertGreater(b.width(),280)
        self.assertGreater(b.height(),500)
        self.assertGreater(p.chats.verticalScrollBar().maximum(),450)
        p.submit('help')
        for i in range(4):
            p.tab(i)
            QTest.qWait(40)
            self.assertFalse(p.grab().isNull())

if __name__=='__main__': unittest.main()
