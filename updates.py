"""Controlled program updates. Only two fixed URLs, no user or model data."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import urllib.request

VERSION = '1.5.0'
ROOT = 'https://raw.githubusercontent.com/NIPUNGARG1608/nipun_jr/main/downloads/'
APP = 'NipunJr.pyz'
PREVIOUS = 'previous.pyz'
LIMIT = 8 * 1024 * 1024

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError('Unexpected redirect from the update server.')

def fetch(name,limit):
    if name not in ('version.json',APP): raise ValueError('Unknown download')
    req=urllib.request.Request(ROOT+name,headers={'User-Agent':'NipunJr-Update','Cache-Control':'no-cache'})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=10) as stream:
        data=stream.read(limit+1)
    if len(data)>limit: raise ValueError('Download exceeds the size limit.')
    return data

def number(s):
    if not isinstance(s,str) or not re.fullmatch(r'[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}',s):
        raise ValueError('Invalid version number')
    return tuple(map(int,s.split('.')))

def check():
    info=json.loads(fetch('version.json',8192))
    number(info['version'])
    if not re.fullmatch('[0-9a-f]{64}',info['sha256']): raise ValueError('Invalid checksum')
    return info

def download(info):
    if number(info['version'])<=number(VERSION): raise ValueError('This version is already installed or newer.')
    data=fetch(APP,LIMIT)
    if hashlib.sha256(data).hexdigest()!=info['sha256']:
        raise ValueError('Download did not match the published checksum. Try again later.')
    return data

def verify(path,version):
    cmd=[sys.executable,'-s',str(path),'--check']
    if version: cmd.append(version)
    subprocess.run(cmd,check=True,timeout=30,cwd=path.parent,
                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

def write_atomic(dest,data):
    fd,tmp=tempfile.mkstemp(dir=dest.parent,suffix='.tmp')
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,dest)
    finally:
        Path(tmp).unlink(missing_ok=True)

def install(base,data,version,backup_db):
    # Never unpack remote paths. The application is one executable Python archive.
    target=base/'app'/APP
    if not target.is_file(): raise ValueError('Run Install.cmd first.')
    if version and number(version)<=number(VERSION): raise ValueError('Old update')
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        candidate=Path(tmp)/APP
        candidate.write_bytes(data)
        verify(candidate,version)
        backups=base/'backups'
        backups.mkdir(exist_ok=True)
        backup_db(backups/f'before-{VERSION}-{time.time_ns()}.sqlite3')
        write_atomic(base/PREVIOUS,target.read_bytes())
        os.replace(candidate,target)

# The small launcher stays alive until the UI has finished. It can start a
# fresh interpreter after the old one has *exited*, including its Qt cleanup.
REOPEN = 75

def supervise(base, args, report):
    import secrets
    target=base/'app'/APP
    restart=False
    while True:
        token=secrets.token_hex(12)
        ack=base/('started-'+token)
        env=dict(os.environ, JUNIOR_LAUNCH_ID=token)
        mode=['--reopened'] if restart else args
        cmd=[sys.executable,'-s',str(target),'--session',*mode]
        try:
            process=subprocess.Popen(cmd,cwd=base,env=env)
        except OSError as exc:
            report('Windows could not start Junior. Run Install.cmd again to repair the existing app.\n'+str(exc))
            return 1
        try:
            deadline=time.monotonic()+25
            while process.poll() is None and not ack.is_file():
                if time.monotonic()>=deadline:
                    report('Junior has not confirmed startup. Check the system tray. If still missing, restart Windows and open Nipun Jr from Start.')
                    break
                time.sleep(.1)
            code=process.wait()
        finally:
            ack.unlink(missing_ok=True)
        if code!=REOPEN:
            if code:
                report('Nipun Jr stopped unexpectedly (exit '+str(code)+'). Your saved data is separate from the app. Check the startup log in '+str(base)+' or run Install.cmd to repair it.')
            return code
        restart=True

def acknowledge_launch(base):
    token=os.environ.get('JUNIOR_LAUNCH_ID','')
    if re.fullmatch('[0-9a-f]{24}',token):
        (base/('started-'+token)).touch()
