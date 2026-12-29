from pathlib import Path
import os
import sys
import tempfile
import subprocess
import unittest
from unittest.mock import patch
import json
import hashlib
import zipfile
os.environ['QT_QPA_PLATFORM']='offscreen'
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import updates
from build import bundle
from core import Store

class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='Local test ')
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.app=self.base/'app'/updates.APP
        self.app.parent.mkdir()
        self.db=Store(self.base/'pip.sqlite3')
        self.addCleanup(self.db.db.close)
        self.db.command('remember my project')
        self.db.command('remind me in 10 minutes to check my notes')
        self.db.set('owner','Alex')
        self.original=(ROOT/'downloads'/updates.APP).read_bytes()
        self.app.write_bytes(self.original)
        self.env=patch.dict(os.environ,{'PIP_PET_HOME':str(self.base)})
        self.env.start()
        self.addCleanup(self.env.stop)
    def test_release(self):
        manifest=json.loads((ROOT/'downloads/version.json').read_text())
        self.assertEqual(updates.VERSION,manifest['version'])
        self.assertEqual(hashlib.sha256(self.original).hexdigest(),manifest['sha256'])
        path=ROOT/'downloads/Nipun-Jr-Windows.zip'
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),manifest['installer_sha256'])
        with zipfile.ZipFile(path) as z:
            self.assertEqual(set(z.namelist()),{'Install.cmd','GUIDE.txt','launch.py',updates.APP})
            self.assertEqual(z.read(updates.APP),self.original)
            self.assertIsNone(z.testzip())
        with zipfile.ZipFile(self.app) as z:
            self.assertEqual(set(z.namelist()),{'__main__.py','core.py','pet.py','updates.py'})
            for n in z.namelist():
                self.assertEqual(z.read(n),(ROOT/('pip_pet.py' if n=='__main__.py' else n)).read_bytes())
    def test_reinstall(self):
        self.app.unlink()
        subprocess.run([sys.executable,str(ROOT/'downloads'/updates.APP),'--install'],check=True,timeout=20)
        self.assertEqual(self.app.read_bytes(),self.original)
        self.assertTrue((self.app.parent/'pip.ico').is_file())
        script=self.app.parent/'pip_pet.py'
        script.write_bytes((ROOT/'launch.py').read_bytes())
        updates.verify(script,updates.VERSION)
        self.assertEqual(self.db.get('owner'),'Alex')
    def test_no_downgrade_or_corrupt_download(self):
        with patch.object(updates,'fetch',return_value=b'bad'):
            with self.assertRaises(ValueError): updates.download({'version':'99.0.0','sha256':'0'*64})
            with self.assertRaises(ValueError): updates.download({'version':'1.0.0','sha256':'0'*64})
        self.assertEqual(self.app.read_bytes(),self.original)
        for v in ['1.2', '2.0.5/../../',None]:
            with self.assertRaises(ValueError): updates.number(v)
    def test_update_and_restore(self):
        with zipfile.ZipFile(self.app) as z:
            files={n:z.read(n) for n in z.namelist()}
        files['updates.py']=files['updates.py'].replace(updates.VERSION.encode(),b'99.0.0')
        new=bundle(files)
        info={'version':'99.0.0','sha256':hashlib.sha256(new).hexdigest()}
        with patch.object(updates,'fetch',side_effect=[json.dumps(info).encode(),new]):
            data=updates.download(updates.check())
            updates.install(self.base,data,info['version'],self.db.backup)
        self.assertEqual(self.app.read_bytes(),new)
        self.assertEqual((self.base/updates.PREVIOUS).read_bytes(),self.original)
        snap=Store(next((self.base/'backups').glob('*.sqlite3')))
        self.assertEqual(len(snap.items()),2)
        self.assertEqual(snap.get('owner'),'Alex')
        snap.db.close()
        self.db.command('task Keep this task')
        updates.install(self.base,(self.base/updates.PREVIOUS).read_bytes(),None,self.db.backup)
        self.assertEqual(self.app.read_bytes(),self.original)
        self.assertEqual(len(self.db.items()),3)
    def test_reject_wrong_release(self):
        with self.assertRaises(subprocess.CalledProcessError):
            updates.install(self.base,self.original,'99.1.0',self.db.backup)
        self.assertFalse((self.base/updates.PREVIOUS).exists())
        self.assertEqual(self.app.read_bytes(),self.original)

    def test_visible_restart_in_real_event_loop(self):
        """Drive a complete packaged update using only a temporary user profile."""
        with zipfile.ZipFile(self.app) as z:
            files={n:z.read(n) for n in z.namelist()}
        script=self.app.parent/'pip_pet.py'
        script.write_bytes((ROOT/'launch.py').read_bytes())
        self.db.set('daily_updates','0')
        self.db.set('welcomed','yes')
        self.db.set('intro13','seen')
        self.db.set('x','-30000')
        self.db.set('y','-30000')
        original=files['__main__.py']
        def instrument(action):
            # Replace only hardware discovery and inject test clicks inside this copy.
            return original.replace(b'        pet.panel.scan()',b'        pass').replace(
                b'    code=app.exec()',action.encode()+b'\n    code=app.exec()')
        files['__main__.py']=instrument("""
    def upgrade():
        (BASE/'old-visible').write_text(str(pet.isVisible() and pet.panel.isVisible()))
        pet.panel.apply_build((BASE/'next.pyz').read_bytes(),'99.0.0')
    QTimer.singleShot(500,upgrade)
    QTimer.singleShot(12000,lambda:QApplication.exit(3))
""")
        self.app.write_bytes(bundle(files))
        files['updates.py']=files['updates.py'].replace(updates.VERSION.encode(),b'99.0.0')
        files['__main__.py']=instrument("""
    def finish():
        rect=app.primaryScreen().availableGeometry()
        ok=(pet.isVisible() and pet.panel.isVisible() and rect.intersects(pet.geometry())
            and rect.intersects(pet.panel.geometry()) and '--reopened' in sys.argv
            and len(db.items())==2 and db.get('owner')=='Alex')
        (BASE/'new-visible').write_text(str(ok))
        pet.quit()
    QTimer.singleShot(550,finish)
""")
        (self.base/'next.pyz').write_bytes(bundle(files))
        subprocess.run([sys.executable,'-s',str(script)],check=True,timeout=26,cwd=self.base)
        self.assertEqual((self.base/'old-visible').read_text(),'True')
        self.assertEqual((self.base/'new-visible').read_text(),'True')
        self.assertFalse((self.base/'instance.lock').exists())
        self.assertFalse(list(self.base.glob('started-*')))
    def test_failed_launch_is_reported(self):
        warnings=[]
        with patch('updates.subprocess.Popen',side_effect=OSError('startup test')):
            self.assertEqual(updates.supervise(self.base,[],warnings.append),1)
        self.assertIn('Install.cmd',warnings[0])
