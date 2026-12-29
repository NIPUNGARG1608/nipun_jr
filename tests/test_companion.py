"""Tests run without a microphone, model, personal artwork or Windows desktop."""
import os, sys, tempfile, time, unittest, zipfile, zlib, struct
from pathlib import Path
from unittest.mock import patch, MagicMock
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Store, HELP
import pip_pet as ui
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt

def blank_sheet():
    def chunk(t,b):
        return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1536,1024,8,6,0,0,0))
            +chunk(b'IDAT',zlib.compress(bytes(1024*(1+1536*4))))+chunk(b'IEND',b''))

class Companion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=ui.QApplication.instance() or ui.QApplication([])
        cls.app.setStyleSheet(ui.STYLE)
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        home=patch.object(ui,'BASE',self.home)
        home.start()
        self.addCleanup(home.stop)
        self.db=Store(':memory:')
        self.db.set('pet','Pip')
        self.pet=ui.Pet(self.db)
        self.panel=self.pet.panel
    def dispose(self):
        for obj in (self.pet.tick,self.pet.clock,self.panel.daily): obj.stop()
        self.pet.tray.hide()
        for w in (self.pet.alert,self.panel,self.pet):
            w.hide()
            w.deleteLater()
        QTest.qWait(50)
    def tearDown(self):
        self.dispose()
        self.db.db.close()
    def test_separate_names(self):
        self.assertEqual(self.panel.title.text(),'Nipun Jr')
        self.panel.petmenu.actions()[1].trigger()
        self.assertEqual(self.panel.title.text(),'Pip')
        self.panel.pname.setText('Coco')
        self.panel.save_profile()
        self.panel.appearance['avatar'].setCurrentIndex(0)
        self.assertEqual(self.db.get('pet'),'Nipun Jr')
        self.panel.petmenu.actions()[1].trigger()
        self.assertEqual(self.panel.title.text(),'Coco')
    def test_pack_and_reopen(self):
        pack=self.home/'sample.zip'
        with zipfile.ZipFile(pack,'w') as z:
            buf=blank_sheet()
            for path in ['poses.png','motion.png']: z.writestr(path,buf)
        self.pet.install_look(pack)
        self.assertEqual(self.pet.look[0],2)
        for i in range(7):
            self.panel.outfit.setCurrentIndex(i)
            self.assertFalse(self.pet.grab().isNull())
        with zipfile.ZipFile(pack,'w') as z: z.writestr('../poses.png',b'bad')
        with self.assertRaises(ValueError): self.pet.install_look(pack)
        self.assertFalse((self.home.parent/'poses.png').exists())
        self.dispose()
        self.pet=ui.Pet(self.db)
        self.panel=self.pet.panel
        self.assertEqual(len(self.pet.sheets),2)
        self.assertEqual(self.pet.look[0],2)
        self.assertEqual(self.pet.outfit,6)
        self.assertEqual(self.panel.title.text(),'Nipun Jr')
    def test_quick_chat_and_commands(self):
        self.pet.quick_chat()
        c=self.pet.pocket
        c.entry.setText('task read slides')
        QTest.keyClick(c.entry,Qt.Key_Return)
        self.assertEqual(self.db.items('task')[0]['title'],'read slides')
        c.present('activity')
        self.assertIn('read slides',c.body.text())
        c.hide()
        self.panel.submit('/mini')
        self.assertTrue(self.pet.mini)
        self.panel.mini_action.trigger()
        self.assertFalse(self.pet.mini)
        self.pet.toggle_visible()
        self.assertFalse(self.pet.isVisible())
        self.pet.quick_chat()
        self.assertTrue(self.pet.isVisible())
        self.panel.submit('/corner')
        self.pet.still=False
        home=self.pet.pos()
        self.panel.submit('walk')
        self.assertIsNotNone(self.pet.goal)
        for i in range(70): self.pet.animate()
        self.assertEqual(self.pet.pos(),home)
        self.panel.submit('sleep')
        self.assertEqual(self.pet.pose(time.monotonic()),'sleep')
        self.panel.submit('wave')
        self.assertEqual(self.pet.pose(time.monotonic()),'joy')
        self.pet.still=True
        self.assertFalse(self.pet.walk())
    def test_mic_only_fills_draft(self):
        voice=self.pet.voice
        proc=MagicMock()
        proc.readAllStandardOutput.return_value=b'READY\r\nopen calculator\r\n'
        voice.proc=proc
        voice.output=b""
        voice.target=self.panel.entry
        with patch.object(self.panel,'submit') as send:
            voice.done(proc,0)
            send.assert_not_called()
            self.assertEqual(self.panel.entry.toPlainText(),'open calculator')
        self.assertIsNone(voice.proc)
        self.assertTrue(all(b.text()=='Mic' for b in voice.buttons))
    def test_offline(self):
        for text in ['list eveuything u can do even your smallest capabilities','What can you do for me?','hey junior, what are your features?']:
            self.assertEqual(self.db.command(text)[0],HELP)
        for question,reply in [('what is 20% of 150','30'),('2 + 5','7'),('how much is 6 times 7','42')]:
            self.assertEqual(self.db.command(question)[0],reply)
        self.assertEqual(self.db.command('can u open gmail')[1][0],'url')
        self.db.command('Add read the slides to my task list')
        self.assertEqual(self.db.items('task')[0]['title'],'read the slides')
        self.db.command('start a 10 minute timer')
        self.assertEqual(len(self.db.items('focus')),1)
        self.assertIsNone(self.db.command('do not open calculator')[1])
