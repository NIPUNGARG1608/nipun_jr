import os,sys,unittest,tempfile,time,zipfile
from pathlib import Path
from unittest.mock import patch,MagicMock
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pip_pet as ui
import core
from PySide6.QtTest import QTest
from test_companion import blank_sheet

class Modes(unittest.TestCase):
    def test_supported_controls(self):
        self.assertTrue(core.thinking_setting({'thinking':{'values':[False,True]}},'a',True))
        self.assertFalse(core.thinking_setting({'thinking':{'values':[False]}},'a',True))
        self.assertEqual(core.thinking_setting({'thinking':{'values':['low','medium','high']}},'a',True),'medium')
        self.assertIsNone(core.thinking_setting({'capabilities':['completion']},'a',True))
    def test_thinking_in_request_only(self):
        calls=[]
        def reply(route,payload,*args,**kwargs):
            calls.append((route,payload))
            if route=='tags': return {'models':[{'name':'local','size':1500000000}]}
            if route=='show': return {'capabilities':['completion','thinking']}
            if route=='chat': return 'answer'
        db=core.Store(':memory:')
        self.addCleanup(db.db.close)
        with patch.object(core,'ollama',side_effect=reply):
            body=core.chat_body(db,[],'Compare two options','local')
            self.assertEqual(core.local_reply(body),'answer')
            payload=calls[-1][1]
            self.assertIs(payload['think'],True)
            self.assertNotIn('reasoning',payload)
            self.assertGreaterEqual(payload['options']['num_predict'],1500)
            db.set('reasoning',0)
            core.local_reply(core.chat_body(db,[],'Compare two options','local'))
            self.assertIs(calls[-1][1]['think'],False)
        self.assertEqual(core.final_text({'message':{'content':'<think>hidden</think> OK','thinking':'hidden'}}),'OK')
        self.assertEqual(core.final_text({'message':{'content':'<think>incomplete'}}),'')
    def test_preview_never_writes(self):
        db=core.Store(':memory:')
        self.addCleanup(db.db.close)
        db.command('task write a book')
        db.command('focus 10')
        original=db.items()
        for phrase in ['task test','remember my keys','done 1','remind me in 15 minutes to stretch','stop focus','open calculator','search for shoes']:
            self.assertIsNotNone(db.command(phrase,preview=True)[1])
            self.assertEqual(original,db.items())

class LiveControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=ui.QApplication.instance() or ui.QApplication([])
        cls.app.setStyleSheet(ui.STYLE)
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        base=patch.object(ui,'BASE',self.home)
        base.start()
        self.addCleanup(base.stop)
        self.db=core.Store(':memory:')
        self.pet=ui.Pet(self.db)
        self.p=self.pet.panel
        self.voice=self.pet.voice
        self.mock=patch.object(self.voice,'run')
        self.audio=self.mock.start()
        self.addCleanup(self.mock.stop)
    def tearDown(self):
        self.voice.stop()
        self.pet.tick.stop()
        self.pet.clock.stop()
        self.p.daily.stop()
        self.pet.tray.hide()
        for w in (self.pet.alert,self.p,self.pet):
            w.hide()
            w.deleteLater()
        QTest.qWait(60)
        self.db.db.close()
    def reply(self,message=''):
        proc=self.voice.proc=MagicMock()
        proc.readAllStandardOutput.return_value=b'READY\r\n'+message.encode()+b'\r\n' if message else b''
        self.voice.output=b''
        self.voice.done(proc,0)
    def listen_again(self):
        self.reply()
        self.assertTrue(self.voice.resume.isActive())
        self.voice.resume.stop()
        self.voice.next_turn()
    def test_verbal_commands(self):
        self.p.talk_button.click()
        self.assertTrue(self.voice.active)
        self.assertEqual(self.audio.call_args.args[0],ui.LISTEN)
        self.reply('Remind me in twenty minutes to practice')
        self.assertEqual(self.audio.call_args.args[0],ui.SPEAK)
        self.assertFalse(self.db.items())
        self.listen_again()
        self.reply('Yes.')
        self.assertEqual(len(self.db.items('alarm')),1)
        self.assertIn('Saved in List',self.audio.call_args.args[1])
        self.listen_again()
        with patch.object(ui,'web') as external:
            self.reply('Open Gmail.')
            external.assert_not_called()
            self.listen_again()
            self.reply('No.')
            external.assert_not_called()
        self.listen_again()
        self.reply('Stop listening.')
        self.assertFalse(self.voice.active)
        self.assertFalse(self.voice.resume.isActive())
    def test_conversation_and_stop(self):
        self.p.set_models({'a':1800000000})
        self.p.talk_button.click()
        with patch.object(ui,'local_reply',return_value='Try prioritising the urgent tasks.') as reply:
            self.reply('How should I plan my day?')
            for i in range(100):
                if not self.p.worker: break
                QTest.qWait(15)
            self.assertIsNone(self.p.worker)
            self.assertTrue(reply.call_args.args[0]['reasoning'])
            self.assertIn('spoken conversation',reply.call_args.args[0]['messages'][0]['content'])
            self.assertEqual(self.audio.call_args.args,(ui.SPEAK,'Try prioritising the urgent tasks.'))
        self.reply()
        self.assertTrue(self.voice.resume.isActive())
        self.p.hide()
        self.assertFalse(self.voice.resume.isActive())
        self.assertFalse(self.voice.active)
    def test_hears_math_without_model(self):
        self.p.talk_button.click()
        self.reply('What is 12 times 3?')
        self.assertEqual(self.audio.call_args.args,(ui.SPEAK,'36'))
        self.listen_again()
        self.p.talk_button.click()
        self.assertFalse(self.voice.active)
        self.assertIsNone(self.voice.target)
    def test_activate_duplicate_download(self):
        with zipfile.ZipFile(self.home/'Nipun-Jr-Looks (2).zip','w') as z:
            z.writestr('poses.png',blank_sheet())
        (self.home/'Nipun-Jr-Looks.zip').write_bytes(b'broken')
        with patch.object(ui.QStandardPaths,'writableLocation',return_value=str(self.home)),patch.object(self.pet,'import_look') as dialog:
            self.p.mylook.click()
            dialog.assert_not_called()
        self.assertEqual(self.pet.look[0],2)
        self.assertEqual(self.p.title.text(),'Nipun Jr')
        self.assertEqual(self.db.get('outfit','0'),'0')
        self.assertTrue((self.home/'personal.zip').exists())
