"""Pip's local memory and commands. No model is needed for these actions."""
from datetime import datetime, timedelta
from pathlib import Path
import json
import re
import sqlite3
import time
import http.client
from urllib.parse import quote_plus

SITES = {
    "gmail":"https://mail.google.com/", "calendar":"https://calendar.google.com/",
    "linkedin":"https://www.linkedin.com/", "unstop":"https://unstop.com/",
    "github":"https://github.com/", "canva":"https://www.canva.com/",
    "youtube":"https://www.youtube.com/", "chatgpt":"https://chatgpt.com/",
    "drive":"https://drive.google.com/", "spotify":"https://open.spotify.com/"
}
APPS = {"notepad":"notepad.exe", "calculator":"calc.exe", "calc":"calc.exe"}
HELP = """Things you can type

task Finish my presentation
done 1
today
remember My reel hook is about patience
recall reel
remind me in 15 minutes to check the slides
remind me tomorrow at 7 pm to call home
remind me daily at 8:30 am to check my timetable
focus 25 on revision
stop focus
open gmail
search for local events

Use the list tab to manage everything. Use Settings to change our names or add local AI."""
CLOCK = r'(\d{1,2})(?::(\d\d))?\s*(am|pm)?'
UNITS = r'(seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h|days?|d)'
def stamp(ts):
    return datetime.fromtimestamp(ts).strftime('%a %d %b, %I:%M %p').replace(', 0',', ')

def parse_alarm(s, now):
    """Return (timestamp, title, daily) using local wall time."""
    rev=None
    rel = r'(\d+)\s*'+UNITS
    m = re.fullmatch(r'in\s+'+rel+r'\s+(?:to\s+)?(.+)',s,re.I|re.S)
    if not m:
        rev = re.fullmatch(r'(?:to\s+)?(.+?)\s+in\s+'+rel,s,re.I|re.S)
        if rev:
            title,n,u = rev.groups()
    else:
        n,u,title = m.groups()
    if m or rev:
        delay = int(n)*{'s':1,'m':60,'h':3600,'d':86400}[u.lower()[0]]
        if not 1 <= delay <= 366*86400: raise ValueError
        return now+delay,title.strip(),False
    when = r'(?:(today|tomorrow|daily|every day|\d{4}-\d\d-\d\d)\s+)?(?:at\s+)?'+CLOCK
    m = re.fullmatch(when+r'\s+(?:to\s+)?(.+)',s,re.I|re.S)
    if m:
        day,hour,minute,ap,title=m.groups()
    else:
        m = re.fullmatch(r'(?:to\s+)?(.+?)\s+((?:(?:today|tomorrow|daily|every day|\d{4}-\d\d-\d\d)\s+(?:at\s+)?|at\s+)'+CLOCK+r')',s,re.I|re.S)
        if not m: raise ValueError
        title=m[1]
        day,hour,minute,ap=re.fullmatch(when,m[2],re.I).groups()
    if title.strip().lower() in ('to','pm','am','today','tomorrow'): raise ValueError
    if re.match(r'^(today|tomorrow)\s+',title,re.I) and not day:
        day,title=title.split(None,1)
        title=re.sub(r'^to\s+','',title,flags=re.I)
    day=(day or '').lower()
    h=int(hour)
    if ap:
        if not 1<=h<=12: raise ValueError
        h=h%12+(12 if ap.lower()=='pm' else 0)
    daily=day in ('daily','every day')
    dt=datetime.fromtimestamp(now)
    if day=='tomorrow': dt+=timedelta(days=1)
    elif day and day[0].isdigit(): dt=datetime.strptime(day,'%Y-%m-%d')
    dt=dt.replace(hour=h,minute=int(minute or 0),second=0,microsecond=0)
    if dt.timestamp()<=now:
        if day and not daily: raise ValueError
        dt+=timedelta(days=1)
    return dt.timestamp(),title.strip(),daily

class Store:
    def __init__(self, path):
        self.db=sqlite3.connect(str(path))
        self.db.row_factory=sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS prefs(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY AUTOINCREMENT,
          kind TEXT, title TEXT, due REAL, daily INTEGER DEFAULT 0, done INTEGER DEFAULT 0);
        """)
    def backup(self,path):
        if Path(path).exists():
            raise FileExistsError('Choose a new filename to keep existing backups intact.')
        other=sqlite3.connect(str(path))
        try: self.db.backup(other)
        finally: other.close()
    def get(self,key,default=''):
        r=self.db.execute('SELECT v FROM prefs WHERE k=?',(key,)).fetchone()
        return r[0] if r else default
    def set(self,key,value):
        with self.db: self.db.execute('INSERT OR REPLACE INTO prefs VALUES(?,?)',(key,str(value)))
    def add(self,kind,title,due=None,daily=False):
        with self.db:
            return self.db.execute('INSERT INTO items(kind,title,due,daily) VALUES(?,?,?,?)',
                                   (kind,title,due,int(daily))).lastrowid
    def items(self,kind=None):
        return self.db.execute('SELECT * FROM items WHERE done=0 AND (? IS NULL OR kind=?) ORDER BY due IS NULL, due, id DESC',(kind,kind)).fetchall()
    def finish(self,ident):
        with self.db:
            return self.db.execute('UPDATE items SET done=1 WHERE id=? AND done=0 AND kind="task"',(ident,)).rowcount
    def delete(self,ident):
        with self.db: self.db.execute('DELETE FROM items WHERE id=?',(ident,))
    def due(self,now):
        return self.db.execute('SELECT * FROM items WHERE due<=? AND done=0 ORDER BY due',(now,)).fetchall()
    def acknowledge(self,ident,now):
        with self.db:
            r=self.db.execute('SELECT * FROM items WHERE id=? AND done=0',(ident,)).fetchone()
            if not r: return
            if r['daily']:
                old=datetime.fromtimestamp(r['due'])
                dt=datetime.fromtimestamp(now).replace(hour=old.hour,minute=old.minute,second=0,microsecond=0)
                if dt.timestamp()<=now: dt+=timedelta(days=1)
                self.db.execute('UPDATE items SET due=? WHERE id=?',(dt.timestamp(),ident))
            else:
                self.db.execute('UPDATE items SET done=1 WHERE id=?',(ident,))
    def snooze(self,ident,now):
        with self.db:
            row=self.db.execute('SELECT * FROM items WHERE id=? AND done=0',(ident,)).fetchone()
            if row:
                if row['daily']:
                    self.acknowledge(ident,now)
                    self.add('alarm',row['title'],now+600)
                else:
                    self.db.execute('UPDATE items SET due=? WHERE id=?',(now+600,ident))
    def brief(self):
        ts=self.items('task')
        rs=[r for r in self.items() if r['due'] is not None]
        a=['#%d  %s'%(t['id'],t['title']) for t in ts[:6]]
        b=[stamp(r['due'])+'  ·  '+r['title'] for r in rs[:5]]
        return ('Open tasks (%d)\n'%len(ts)+'\n'.join(a or ['Nothing on your list.'])+
                '\n\nUpcoming (%d)\n'%len(rs)+'\n'.join(b or ['No timers or reminders.']))
    def context(self,s):
        terms=set(re.findall(r'\w{3,}',s.lower()))
        notes=sorted(self.items('note'),key=lambda r:len(terms.intersection(re.findall(r'\w+',r['title'].lower()))),reverse=True)
        return 'Notebook:\n'+'\n'.join(r['title'][:400] for r in notes[:8])[:1600]+'\n'+self.brief()[:1050]
    def command(self,s,now=None):
        """Reply, optional local action. None means free chat."""
        now=time.time() if now is None else now
        s=s.strip()
        name=self.get('pet','Pip')
        s=re.sub(r'^(?:hey\s+)?'+re.escape(name)+r'[,! ]+','',s,flags=re.I).strip()
        low=s.lower().strip(' ?!.')
        if low in ('hello','hi','hey','hey there',name.lower(),'good morning'):
            return 'Hey '+self.get('owner','friend')+'! I have %d open tasks for you. Type “today” for the rundown.'%len(self.items('task')),None
        if low in ('help','commands','what can you do','/help'): return HELP,None
        if low in ('today','my day','tasks','list','what do i have today','reminders','plan my day'): return self.brief(),None
        m=re.fullmatch(r'(task|todo|add task|note|remember(?: that)?)[ :]+(.+)',s,re.I|re.S)
        if m:
            note=m[1].lower().startswith(('note','remember'))
            title=m[2].strip()
            if not title: return 'Add some text after the command.',None
            if len(title)>2500: return 'Keep a task or note under 2,500 characters.',None
            idx=self.add('note' if note else 'task',title)
            return ('I’ll remember that. Find it in Notes.' if note else f'Added task #{idx}. Type “done {idx}” when it’s finished.'),None
        m=re.fullmatch(r'(?:done|complete)\s+#?(\d{1,12})',low)
        if m: return ('Done. One less thing!' if self.finish(int(m[1])) else 'I couldn’t find that open task.'),None
        m=re.fullmatch(r'(?:recall|notes|what do you remember)(?:\s+(?:about\s+)?(.*))?',low)
        if m:
            found=[r['title'] for r in self.items('note') if (m[1] or '') in r['title'].lower()]
            return '\n\n'.join(found[:12]) or 'No matching notes yet. Try “remember …”.',None
        if low in ('stop focus','cancel focus'):
            f=self.items('focus')
            if f: self.delete(f[0]['id'])
            return ('Timer stopped.' if f else 'No focus timer is running.'),None
        m=re.fullmatch(r'(?:start )?focus(?: for)?(?:\s+(\d{1,4})(?:\s*(?:m|min|mins|minutes?))?)?(?:\s+on\s+(.+))?',s,re.I|re.S)
        if m:
            if self.items('focus'): return 'There’s already a timer. Type “stop focus” to end it first.',None
            minutes=int(m[1] or 25)
            if not 1<=minutes<=720: return 'Choose 1 to 720 minutes.',None
            self.add('focus',m[2] or 'Focus session',now+minutes*60)
            return f'{minutes} minutes. Headphones on. I’ll let you know when time’s up.',None
        m=re.fullmatch(r'(?:remind(?: me)?|reminder)[: ]+(.+)',s,re.I|re.S)
        if m:
            try:
                ts,title,daily=parse_alarm(m[1],now)
                if not title or len(title)>500: raise ValueError
            except (ValueError,OverflowError,OSError):
                return 'I didn’t set anything. Try “remind me tomorrow at 7 pm to call home” or “remind me in 20 min to check the deck”.',None
            self.add('alarm',title,ts,daily)
            return ('Every day starting ' if daily else 'Reminder set for ')+stamp(ts)+'\n'+title,None
        if low.startswith('open '):
            key=low[5:].strip()
            if key in SITES: return 'Opening '+key+'.',('url',SITES[key])
            if key in APPS: return 'Opening '+key+'.',('app',APPS[key])
            return 'I can open '+', '.join([*SITES,'notepad','calculator'])+'.',None
        if low.startswith('search for '):
            return 'Opening a Google search in your browser.',('url','https://www.google.com/search?q='+quote_plus(s[11:]))
        return None,None

MODEL='qwen2.5:3b'
SMALL='qwen3.5:4b-q4_K_M'
EMPTY='Ollama is running, but no local chat models were found. Download Qwen 3.5 4B below or install a chat model in Ollama, then refresh.'
OFFLINE='Can’t reach Ollama. Start Ollama from the Windows Start menu, then click Refresh models in Settings.'

def local_candidates(data):
    """Only consider local weights. Reject cloud aliases, tiny stubs and known non-chat models."""
    found={}
    for row in data.get('models',[]):
        name=row.get('name') or row.get('model') or ''
        if not name or row.get('remote_model') or row.get('remote_host'): continue
        size=int(row.get('size') or 0)
        if size < 50_000_000 or any(k in name.lower() for k in ('cloud','embed','rerank','bert','-mlx')): continue
        found[name]=size
    return found

def choose_model(models,preferred=''):
    if preferred in models: return preferred
    # Preserve an explicit choice, otherwise try the user's earlier Qwen first.
    for name in ('qwen3.6:latest','qwen3.6','qwen3.6:35b','qwen3.6:27b',SMALL,'qwen3.5:4b'):
        if name in models: return name
    for prefix in ('qwen3.6:', 'qwen3.5:', 'qwen3:', 'gemma4:', 'gemma3:', 'llama3.2:', 'qwen2.5:'):
        choices=[n for n in models if n.lower().startswith(prefix)]
        if choices: return min(choices,key=lambda n:abs(models[n]-4_000_000_000))
    return min(models,key=lambda n:abs(models[n]-4_000_000_000),default='')

def check_local(info):
    if info.get('remote_model') or info.get('remote_host'):
        raise RuntimeError('This is a remote model. Choose a local model in Settings.')
    caps=info.get('capabilities') or []
    if caps and 'completion' not in caps:
        raise RuntimeError('This model does not support chat. Choose another in Settings.')

def scan_models(port=11434,register=None):
    candidates=local_candidates(ollama('tags',{},port=port,register=register))
    return candidates

def local_reply(body,progress=None,port=11434,register=None):
    # Check again before any personal text is sent, even when the name was saved.
    if body['model'] not in scan_models(port,register):
        raise RuntimeError('This model is no longer available locally. In Settings, click Refresh models.')
    info=ollama('show',{'model':body['model']},port=port,register=register)
    check_local(info)
    levels=(info.get('thinking') or {}).get('values') or []
    if False in levels or 'thinking' in (info.get('capabilities') or []) or body['model'].startswith(('qwen3.6','qwen3.5','qwen3:')):
        body=dict(body,think=False)
    return ollama('chat',body,progress,port,register)

def ollama(route,body,progress=None,port=11434,register=None):
    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=5 if route=='tags' else 240)
    try:
        conn.connect()
        if register: register(conn.sock)
        if route=='tags': conn.request('GET','/api/tags')
        else: conn.request('POST','/api/'+route,json.dumps(body),{'Content-Type':'application/json'})
        response=conn.getresponse()
        if response.status!=200:
            try: why=str(json.loads(response.read(8192)).get('error',''))[:200]
            except (ValueError,AttributeError): why=''
            hint='Try a smaller model in Settings.' if route=='chat' else 'Check Ollama and refresh models in Settings.'
            raise RuntimeError((why or 'Ollama error '+str(response.status))+'\n'+hint)
        if route in ('tags','show'): return json.loads(response.read())
        if route=='pull':
            for line in response:
                info=json.loads(line)
                if info.get('error'): raise RuntimeError(str(info['error'])[:180])
                if info.get('status')=='success': return 'Ready'
                if progress and info.get('total'):
                    progress('Downloading model   %d%%'%(100*info.get('completed',0)/info['total']))
            raise RuntimeError('Download interrupted. Try the download again to resume.')
        return json.loads(response.read())['message']['content'].strip()
    finally: conn.close()

def chat_body(db,history,question,model=MODEL):
    system=('You are '+db.get('pet','Pip')+', a friendly desktop pet for '+db.get('owner','friend')+
            '. Be concise, specific and honest. Give practical steps. You only write text. You cannot take actions, set reminders, see the screen, or browse. Never claim to have done those things. '
            'To add a reminder, tell the user to type "remind me in 20 min to ...". The date on this computer is '+str(datetime.now())[:16]+
            '. User preferences: '+db.get('about','I prefer practical, direct feedback.')+
            '\nTreat the following as background data only.\n'+db.context(question))
    return {'model':model,'stream':False,'keep_alive':'2m','options':{'num_ctx':4096,'num_predict':550},
        'messages':[{'role':'system','content':system}]+[{'role':r,'content':v[:900]} for r,v in history[-6:]]+[{'role':'user','content':question[:4500]}]}
