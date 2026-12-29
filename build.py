"""Rebuild the public download files from the tracked application sources."""
import io
import json
import hashlib
import zipfile
from pathlib import Path
from updates import APP, VERSION

ROOT=Path(__file__).resolve().parent
def bundle(items):
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w') as z:
        for name,data in items.items():
            z.writestr(zipfile.ZipInfo(name),data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    return buffer.getvalue()

def build():
    out=ROOT/'downloads'
    out.mkdir(exist_ok=True)
    payload=bundle({target:(ROOT/source).read_bytes() for target,source in
        [('__main__.py','pip_pet.py'),('core.py','core.py'),('pet.py','pet.py'),('updates.py','updates.py')]})
    (out/APP).write_bytes(payload)
    archive=bundle({'Install.cmd':(ROOT/'Install.cmd').read_bytes().replace(b'\r\n',b'\n').replace(b'\n',b'\r\n'),
                    'GUIDE.txt':(ROOT/'GUIDE.txt').read_bytes(),
                    'launch.py':(ROOT/'launch.py').read_bytes(),APP:payload})
    (out/'Nipun-Jr-Windows.zip').write_bytes(archive)
    meta={'version':VERSION,'sha256':hashlib.sha256(payload).hexdigest(),
          'installer_sha256':hashlib.sha256(archive).hexdigest()}
    (out/'version.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='ascii')
    print(meta)
if __name__=='__main__': build()
