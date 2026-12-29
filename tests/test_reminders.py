import os
import sys
import unittest
import tempfile
from pathlib import Path
from datetime import datetime
from unittest.mock import patch
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Store
import pip_pet as ui
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt,QDateTime

class ReminderTests(unittest.TestCase):
    def setUp(self):
        self.db=Store(':memory:')
        self.addCleanup(self.db.db.close)
        self.now=datetime(2026,12,29,10,15).timestamp()
    def test_conversational(self):
        cases=[
            ('Hey Junior, could you remind me to call home tomorrow at 7 pm?',117900,'call home'),
            ('please remind me of my appointment in 10 minutes.',600,'my appointment'),
            ('remind me to call in five minutes',300,'call'),
            ('can u remind me after an hour to take the cake out',3600,'take the cake out'),
            ('set a reminder for my class at 11 am today',2700,'my class'),
            ('Nipun Jr., remind me about swimming at 6:30 pm tomorrow',116100,'swimming'),
            ('I have an interview at 2 pm, remind me about it',13500,'I have an interview'),
            ('Remind me to stretch after half an hour',1800,'stretch'),
            ('Junior please remind me at 7 pm tomorrow to send slides',117900,'send slides'),
            ('remind me in 10 seconds to test',10,'test')]
        for case,offset,title in cases:
            with self.subTest(case=case):
                reply,action=self.db.command(case,self.now)
                self.assertIsNone(action)
                self.assertIn('Saved in List',reply)
                r=self.db.db.execute('SELECT * FROM items ORDER BY id DESC LIMIT 1').fetchone()
                self.assertEqual(r['title'],title)
                self.assertEqual(r['due'],self.now+offset)
        self.assertIn('Upcoming (10)',self.db.command('show me my upcoming tasks')[0])
    def test_picker_needed(self):
        for request in ['remind me of that later','remind me about the presentation at 5','remind me at 8 pm',
                        'remind me to call at 6 pm on Monday','remind me to submit tomorrow',
                        'remind me to call at 8 pm and 9 pm','notify me tomorrow','remind me to exercise in 0 minutes']:
            with self.subTest(request=request):
                self.assertEqual(self.db.command(request,self.now)[1][0],'pick')
        self.assertEqual(self.db.items(),[])
    def test_no_accidental_alarm(self):
        for phrase in ["don't remind me in 10 min to call", 'do not remind me to call at noon','remove my reminder','show reminders']:
            self.db.command(phrase,self.now)
        self.assertEqual(self.db.items(),[])

class DialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=ui.QApplication.instance() or ui.QApplication([])
        cls.app.setStyle('Fusion')
        cls.app.setStyleSheet(ui.STYLE)
    def setUp(self):
        self.db=Store(':memory:')
        self.pet=ui.Pet(self.db)
        self.p=self.pet.panel
        QTest.qWait(40)
    def tearDown(self):
        self.pet.tick.stop()
        self.pet.clock.stop()
        self.pet.tray.hide()
        for w in (self.p,self.pet.alert,self.pet):
            w.hide();w.deleteLater()
        QTest.qWait(60)
        self.db.db.close()
    def test_list_offline(self):
        self.p.tab(1)
        self.p.entry.setPlainText('Can you remind me about class in 10 mins?')
        QTest.keyClick(self.p.entry,Qt.Key_Return)
        self.assertEqual(len(self.db.items('alarm')),1)
        self.assertFalse(self.db.items('task'))
        self.assertIn('Saved in List',self.p.talk.itemAt(self.p.talk.count()-1).widget().text())
        self.assertIn('1',self.p.tabs[1].text())
    def test_popup_with_ai(self):
        self.p.set_models({'fake':123456789})
        with patch.object(ui,'local_reply') as model:
            self.p.submit('Hey Junior, remind me about my call later')
            d=self.p.picker_dialog
            self.assertIn('my call',d.title.text())
            self.assertFalse(self.db.items())
            d.when.setDateTime(QDateTime.currentDateTime().addSecs(-300))
            d.save.click()
            self.assertFalse(self.db.items())
            d.later(30)
            d.save.click()
            self.assertEqual(len(self.db.items('alarm')),1)
            model.assert_not_called()
    def test_task_to_alert(self):
        self.db.command('task the original')
        self.p.tab(1)
        btn=next(b for b in self.p.lists.findChildren(ui.QPushButton) if b.text()=='Remind')
        btn.click()
        self.assertEqual(self.p.picker_dialog.title.text(),'the original')
        self.p.picker_dialog.save.click()
        self.assertEqual(len(self.db.items('alarm')),1)
        self.assertEqual(len(self.db.items('task')),1)
    def test_reopen_and_customise(self):
        self.assertEqual(self.p.title.text(),'Nipun Jr')
        self.pet.change_look('hair',2)
        self.pet.change_look('beard',1)
        self.assertEqual(self.pet.look,(0,2,1))
        with tempfile.TemporaryDirectory() as root, patch.object(ui,'BASE',Path(root)):
            self.pet.hide()
            self.p.hide()
            (Path(root)/'show.request').touch()
            self.pet.second()
            self.assertTrue(self.p.isVisible())
            self.assertTrue(self.pet.isVisible())
            self.assertLess(abs(self.pet.geometry().center().x()-self.app.primaryScreen().availableGeometry().center().x()),3)
    def test_cancel(self):
        self.p.fill('@reminder')
        self.p.picker_dialog.reject()
        self.assertFalse(self.db.items())
