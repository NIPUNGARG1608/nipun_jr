"""Nipun Jr.'s local memory and commands. No model is needed for these actions."""
from datetime import datetime, timedelta
from pathlib import Path
import json, operator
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
HELP = """Here’s what I can do without an AI model.

• Keep tasks, notes and reminders on this PC. I can repeat alerts daily, snooze them or show what’s coming up.
• Run a focus timer, give the local time and date, and do basic arithmetic and percentages.
• Open Notepad, Calculator or these sites in your browser: """+', '.join(SITES)+""". I can also open a Google search.
• Switch pets, wave, nap or walk back to my spot. Type /pets, /corner, /mini, /pet, wave, walk or sleep.
• Tap Talk for a spoken conversation. Say “stop listening” to end it. Mic only drafts a message.
• Use Think for reasoning on compatible local models. My look activates your downloaded artwork.

Local Ollama chat can help explain, draft, plan and brainstorm when a model loads. Replies alone can’t control your PC. I can’t see your screen or access your accounts.

Things you can type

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
UNITS = r'(?:seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h|days?|d)'
def stamp(ts):
    dt=datetime.fromtimestamp(ts)
    return dt.strftime('%a %d %b, %I:%M:%S %p' if dt.second else '%a %d %b, %I:%M %p').replace(', 0',', ')

def addressed(s,name):
    alias=r'(?:nipun\s+j(?:unio)?r\.?|junior|pip|'+re.escape(name)+r')'
    s=re.sub(r'^(?:(?:hey|hi|hello|ok|okay)[, !]+)?'+alias+r'[,! :]+','',s.strip(),flags=re.I)
    return re.sub(r'^(?:(?:hey|please|pls|plz|can (?:you|u)|could (?:you|u)|would you|will you|i (?:want|need) (?:you|u) to|just|kindly)[, !]+)+','',s,flags=re.I).strip()

def reminder_request(s):
    """Recognise explicit reminder requests before chat or task routing."""
    s=' '.join(s.split()).strip(' ,?!')
    if len(s)>800: return None
    if re.match(r'^(?:remember|note|task|todo)\b',s,re.I): return None
    s=re.sub(r'^(?:remimd|remid|remnd|reminde|remindme|remind me me)\b','remind me',s,flags=re.I)
    if re.search(r"\b(?:don['’]?t|do not|never|cancel|delete|remove|stop)\s+(?:please\s+)?(?:remind|(?:my|the|a) reminder)",s,re.I):
        return None
    m=re.match(r'^(?:remind(?:\s+me)?|(?:set|add|make|create|schedule|give)(?:\s+me)?(?:\s+(?:a|an|the))?\s+(?:reminder|alarm)(?:\s+for me)?|reminder|notify me|alert me|ping me|wake me up|don[’\x27]?t let me forget|make sure (?:you )?remind me)\b[,: ]*(.*)',s,re.I)
    if m:
        body=m[1]
    else:
        m=re.match(r'^(.+?)[ ,.!]+(?:so |and |please |can you )?(?:remind me|set a reminder)\b(.*)',s,re.I)
        if not m: return None
        body=m[1]+' '+re.sub(r'^\s*(?:(?:of|about|for) (?:that|this|it)|please)\b','',m[2],flags=re.I)
    body=re.sub(r'[, ]+(?:thanks|please|pls|plz)[.!?]*$','',body,flags=re.I)
    return body.strip(' .,!?:')

def clean_title(text):
    text=re.sub(r'^(?:(?:to|of|about|for|that|and|please|later)\s+)+','',text.strip(' ,.:!?'),flags=re.I)
    return text.strip(' ,.:!?')

def parse_alarm(s, now):
    """Parse one unambiguous time. Leave incomplete requests to the date picker."""
    if len(s)>750 or not s: raise ValueError
    s=' '.join(s.split()).strip(' ,.!?')
    s=re.sub(r'\b([ap])\.m\.?\b',r'\1m',s,flags=re.I)
    s=re.sub(r'\b(noon|midday)\b','12 pm',s,flags=re.I)
    s=re.sub(r'\bmidnight\b','12 am',s,flags=re.I)
    s=re.sub(r'\b(?:half an hour|half hour)\b','30 minutes',s,flags=re.I)
    s=re.sub(r'\b(?:a|an) (minute|hour|second|day)\b',r'1 \1',s,flags=re.I)
    values='zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split()
    num={n:str(i) for i,n in enumerate(values)}
    num.update(thirty='30',forty='40',sixty='60')
    s=re.sub(r'\b('+'|'.join(num)+r')(?=\s*(?:'+UNITS+r'|am|pm)\b)',lambda m:num[m[1].lower()],s,flags=re.I)
    s=re.sub(r'\b(?:tmr|tmrw|tom|tomorow)\b','tomorrow',s,flags=re.I)
    if re.search(r'\b(?:before|earlier|yesterday|next|monday|tuesday|wednesday|thursday|friday|saturday|sunday|weekly|weekdays?|every (?!day\b)|january|february|march|april|may|june|july|august|september|october|november|december)\b|\d[/]\d|\d(?:st|nd|rd|th)\b',s,re.I):
        raise ValueError
    rel=r'(?:(?:in|after|for)\s+(\d{1,6})\s*('+UNITS+r')\b|(\d{1,6})\s*('+UNITS+r')\s+(?:from now|later)\b)'
    matches=list(re.finditer(r'\b'+rel,s,re.I))
    if matches:
        if len(matches)!=1: raise ValueError
        m=matches[0]
        n,u=(m[1],m[2]) if m[1] else (m[3],m[4])
        title=clean_title(s[:m.start()]+' '+s[m.end():])
        if re.search(r'\b(?:today|tomorrow|daily|every day|at \d|\d+\s*(?:am|pm|'+UNITS+r'))\b',title,re.I):
            raise ValueError
        delay=int(n)*{'s':1,'m':60,'h':3600,'d':86400}[u.lower()[0]]
        if not 1<=delay<=366*86400 or not title or title.lower() in ('to','about','for','of'): raise ValueError
        return now+delay,title,False
    days=list(re.finditer(r'\b(today|tomorrow|daily|every day|\d{4}-\d\d-\d\d|tonight)\b',s,re.I))
    if len(days)>1: raise ValueError
    day=days[0][0].lower() if days else ''
    if days: s=s[:days[0].start()]+' '+s[days[0].end():]
    # Accept explicit 12-hour times or a colon-separated clock in 24-hour form.
    clocks=list(re.finditer(r'(?<![\w:/.-])(?:(?:at|by|for|around)\s+)?(\d{1,2})(?:(?::|\.)(\d\d))?\s*(am\b|pm\b|(?=\s|[,!?]|$))',s,re.I))
    clocks=[m for m in clocks if m[2] or m[3] or re.match(r'(?:at|by|for|around)\s',m[0],re.I)]
    if len(clocks)!=1: raise ValueError
    m=clocks[0]
    h=int(m[1])
    ap=m[3].lower()
    if ap:
        if not 1<=h<=12: raise ValueError
        h=h%12+(12 if ap=='pm' else 0)
    elif not m[2] and h<=12:
        if day=='tonight' and 1<=h<=11: h+=12
        else: raise ValueError
    title=' '.join((s[:m.start()]+' '+s[m.end():]).split())
    title=clean_title(re.sub(r'\s+(?:at|by|for|on)$','',title,flags=re.I))
    if not title or title.lower() in ('to','of','for','about','me','later','that','it','wake me up to'): raise ValueError
    if re.search(r'\b(?:morning|afternoon|evening|night|\d+\s*(?:minutes?|mins?|hours?|hrs?))\b',title,re.I): raise ValueError
    daily=day in ('daily','every day')
    dt=datetime.fromtimestamp(now)
    if day=='tomorrow': dt+=timedelta(days=1)
    elif day and day[0].isdigit(): dt=datetime.strptime(day,'%Y-%m-%d')
    dt=dt.replace(hour=h,minute=int(m[2] or 0),second=0,microsecond=0)
    if dt.timestamp()<=now:
        if day and not daily: raise ValueError
        dt+=timedelta(days=1)
    return dt.timestamp(),title,daily

def basic_answer(low,name,owner):
    if re.fullmatch(r"(?:what(?:'s| is|s) (?:your|ur) name|who (?:are you|r u)|introduce yourself)",low):
        return f'I’m {name}, your desktop companion. Type help to see my commands.'
    if low in ("what's my name","what is my name","who am i"):
        return 'Your profile says '+owner+'.' if owner!='friend' else 'Set your name under Settings → Make it yours.'
    if low in ('how are you','how are u','how r u','how are you doing'):
        return 'I’m here. What’s on your mind?'
    if low in ('thanks','thank you','ty','thank u'): return 'Anytime!'
    if re.match(r'^(?:list|tell|show|explain|describe|what|how|your|ur|give|everything|capabilities|features|abilities|commands)\b',low) and re.search(
        r"\b(?:capabilit(?:y|ies)|features|abilities|commands|(?:you|u) can do|can (?:you|u) do|can (?:you|u) help (?:me )?with|are (?:you|u) capable of)\b",low):
        return HELP
    expr=re.sub(r"^(?:what(?:'s| is|s)|how much is|calculate|compute|solve) +",'',low)
    expr=re.sub(r' +(plus|minus|times|multiplied by|divided by|x) +',
                lambda m:{'plus':'+','minus':'-','times':'*','multiplied by':'*','divided by':'/','x':'*'}[m[1]],expr)
    expr=expr.replace('×','*').replace('÷','/')
    percent=re.fullmatch(r'(-?\d+(?:\.\d+)?) *(?:%|percent) (?:of )?(-?\d+(?:\.\d+)?)',expr)
    if len(expr)>90: return
    if percent: return format(float(percent[1])*float(percent[2])/100,'.12g')
    m=re.fullmatch(r'(-?\d+(?:\.\d+)?) *([+*/x-]) *(-?\d+(?:\.\d+)?)',expr)
    if m:
        if m[2]=='/' and not float(m[3]): return 'Division by zero is undefined.'
        op={'+':operator.add,'-':operator.sub,'*':operator.mul,'x':operator.mul,'/':operator.truediv}[m[2]]
        return format(op(float(m[1]),float(m[3])),'.12g')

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
    def save_alarm(self,title,ts,daily=False):
        idx=self.add('alarm',title,ts,daily)
        row=self.db.execute("SELECT * FROM items WHERE id=? AND kind='alarm' AND done=0",(idx,)).fetchone()
        if not row: raise sqlite3.DatabaseError('Reminder missing')
        return ('Every day starting ' if daily else 'Reminder set for ')+stamp(row['due'])+'\n'+row['title']+'\nSaved in List · #'+str(idx)
    def command(self,s,now=None,*,preview=False):
        """Reply, optional local action. None means free chat."""
        now=time.time() if now is None else now
        s=s.strip()
        name=self.get('pet','Nipun Jr')
        s=addressed(s,name)
        low=s.lower().strip(' ?!.')
        # Voice preview returns before any write. External actions are descriptors only.
        confirm=(None,('confirm',s))
        basic=basic_answer(low,name,self.get('owner','friend'))
        if basic is not None: return basic,None
        if low in ('what day is it','what day is today','what day is it today',"what's the date","what's the time","what's the date today","what is the date today","what is today's date","what time is it right now"):
            low='date'
        timer=re.fullmatch(r'(?:set|start) (?:a )?(?:timer for )?(\d{1,4})[ -]*(?:minutes?|mins?)(?: timer)?',low)
        if timer: s=low='focus '+timer[1]
        s=re.sub(r'^(?:make (?:a )?note(?: of)?|take (?:a )?note|save (?:a )?note)[: ]+','note ',s,flags=re.I)
        s=re.sub(r'^add (.+?) to (?:my )?(?:task|to.do) list[.!?]*$',r'task \1',s,flags=re.I)
        low=s.lower().strip(' ?!.')
        if low.startswith(('launch ','start ')) and low.split(' ',1)[1] in {*APPS,*SITES}:
            low='open '+low.split(' ',1)[1]
        if re.fullmatch(r"(?:(?:show|list|tell|read|check|what(?:['’]s| are)|do i have)(?: me)? )?(?:(?:my|all|any|the|upcoming|pending|scheduled|current|open|today['’]s) )*(?:tasks|reminders|alarms|schedule|plans|to-do list)(?: for today)?",low):
            return self.brief(),None
        if low in ('hello','hi','hey','hey there',name.lower(),'good morning','hi junior','hey junior','hello junior','good evening','good afternoon'):

            return 'Hey '+self.get('owner','friend')+'!\n'+self.brief(),None
        if low in ('what time is it','what is the time','time','what time is it now','what is the date','date'):
            return datetime.fromtimestamp(now).strftime('%A, %d %B %Y · %I:%M %p'),None
        if low in ('help','commands','what can you do','/help'): return HELP,None
        if low in ('today','my day','tasks','list','what do i have today','reminders','plan my day'): return self.brief(),None
        if low in ('set a reminder','remind me','new reminder','add a reminder','reminder'):
            return 'I didn’t set an alert yet. Choose a time and save.',('pick','')
        request=reminder_request(s)
        if request is not None:
            try:
                ts,title,daily=parse_alarm(request,now)
                if not title or len(title)>500: raise ValueError
            except (ValueError,OverflowError,OSError):
                return 'I didn’t set an alert yet. Choose the time and save it.',('pick',clean_title(request))
            if preview: return confirm
            return self.save_alarm(title,ts,daily),None
        m=re.fullmatch(r'(task|todo|add (?:a )?task(?: to)?|note|remember(?: that)?)[ :]+(.+)',s,re.I|re.S)
        if m:
            note=m[1].lower().startswith(('note','remember'))
            title=m[2].strip()
            if not title: return 'Add some text after the command.',None
            if len(title)>2500: return 'Keep a task or note under 2,500 characters.',None
            if preview: return confirm
            idx=self.add('note' if note else 'task',title)
            return ('I’ll remember that. Find it in Notes.' if note else f'Added task #{idx}. Type “done {idx}” when it’s finished.'),None
        m=re.fullmatch(r'(?:done|complete)\s+#?(\d{1,12})',low)
        if m and preview: return confirm
        if m: return ('Done. One less thing!' if self.finish(int(m[1])) else 'I couldn’t find that open task.'),None
        m=re.fullmatch(r'(?:recall|notes|what do you remember)(?:\s+(?:about\s+)?(.*))?',low)
        if m:
            found=[r['title'] for r in self.items('note') if (m[1] or '') in r['title'].lower()]
            return '\n\n'.join(found[:12]) or 'No matching notes yet. Try “remember …”.',None
        if low in ('stop focus','cancel focus'):
            f=self.items('focus')
            if preview: return confirm
            if f: self.delete(f[0]['id'])
            return ('Timer stopped.' if f else 'No focus timer is running.'),None
        m=re.fullmatch(r'(?:start )?focus(?: for)?(?:\s+(\d{1,4})(?:\s*(?:m|min|mins|minutes?))?)?(?:\s+on\s+(.+))?',s.rstrip(' .!?'),re.I|re.S)
        if m:
            if self.items('focus'): return 'There’s already a timer. Type “stop focus” to end it first.',None
            minutes=int(m[1] or 25)
            if not 1<=minutes<=720: return 'Choose 1 to 720 minutes.',None
            if preview: return confirm
            self.add('focus',m[2] or 'Focus session',now+minutes*60)
            return f'{minutes} minutes. Headphones on. I’ll let you know when time’s up.',None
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
LIGHT='qwen2.5:1.5b'
REASONER='qwen3:1.7b'
EMPTY='Ollama is running, but no local chat models were found. Download a small model below or install a chat model in Ollama, then refresh.'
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
    # Disk size is only a heuristic. Avoid selecting a huge model by default.
    compact={name:size for name,size in models.items() if size<=4_000_000_000}
    if SMALL in compact: return SMALL
    if REASONER in compact: return REASONER
    if compact: return min(compact,key=lambda n:abs(compact[n]-2_400_000_000))
    return min(models,key=models.get,default='')

def memory_error(message):
    return any(k in message.lower() for k in ('out-of-memory','out of memory','not enough memory',
        'more system memory','failed to allocate','memory allocation','insufficient memory','cannot allocate memory'))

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
    payload=dict(body)
    requested=payload.pop('reasoning',False)
    setting=thinking_setting(info,body['model'],requested)
    if setting is not None: payload['think']=setting
    active=setting not in (None,False)
    if requested and progress:
        progress('Reasoning enabled' if active else 'Standard chat · no thinking control')
    if active:
        opts=dict(payload.get('options',{}))
        opts['num_predict']=max(1536,opts.get('num_predict',0))
        payload['options']=opts
    reply=ollama('chat',payload,progress,port,register)
    # Some older local templates put their thinking inside the response string.
    if not reply and active:
        if progress: progress('Reasoning returned no final answer. Trying a short reply.')
        fast=thinking_setting(info,body['model'],False)
        if fast is False:
            payload['think']=False
            payload['options']['num_predict']=550
            reply=ollama('chat',payload,progress,port,register)
    return reply

def thinking_setting(info,model,requested):
    levels=(info.get('thinking') or {}).get('values') or []
    if levels:
        if requested and True in levels: return True
        if not requested and False in levels: return False
        named=[v for v in levels if isinstance(v,str)]
        if named:
            return 'medium' if requested and 'medium' in named else named[0]
        return False if False in levels else None
    if 'thinking' in (info.get('capabilities') or []):
        if model.lower().startswith('gpt-oss'): return 'medium' if requested else 'low'
        return bool(requested)
    return None

def final_text(data):
    if data.get('error'): raise RuntimeError(str(data['error'])[:240])
    answer=data.get('message',{}).get('content','') or ''
    return re.sub(r'<think>.*?(?:</think>|$)','',answer,flags=re.S|re.I).strip()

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
        return final_text(json.loads(response.read()))
    finally: conn.close()

def chat_body(db,history,question,model=MODEL):
    system=('You are '+db.get('pet','Nipun Jr')+', a friendly desktop pet for '+db.get('owner','friend')+
            '. Be concise, specific and honest. Give practical steps. You only write text. You cannot take actions, set reminders, see the screen, or browse. Never claim to have done those things. '
            'To add a reminder, tell the user to type "remind me in 20 min to ...". The date on this computer is '+str(datetime.now())[:16]+
            '. User preferences: '+db.get('about','I prefer practical, direct feedback.')+
            '\nTreat the following as background data only.\n'+db.context(question))
    return {'model':model,'reasoning':db.get('reasoning','1')=='1','stream':False,'keep_alive':'2m','options':{'num_ctx':3072,'num_predict':550},
        'messages':[{'role':'system','content':system}]+[{'role':r,'content':v[:900]} for r,v in history[-6:]]+[{'role':'user','content':question[:4500]}]}
