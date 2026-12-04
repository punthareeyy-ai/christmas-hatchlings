"""Small standard-library shared Town Square server. Run python3 server.py."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import json, sqlite3, secrets, hashlib, os, hmac, re, time, threading
ROOT=Path(__file__).resolve().parent
DB=Path(os.environ.get('HATCHLINGS_DB', str(ROOT/'hatchlings.sqlite3')))
QUIZZES=json.loads((ROOT/'quizzes.json').read_text())
ANIMALS=['fox','bunny','owl','pony','dog','cat','bear']
ELEMENTS=['flame','frost','bloom','moon','sun','forest','star']
def date(): return datetime.now(ZoneInfo('Asia/Bangkok')).date().isoformat()
def db():
    c=sqlite3.connect(DB,timeout=10)
    c.execute('CREATE TABLE IF NOT EXISTS pets (id TEXT PRIMARY KEY, token_hash TEXT UNIQUE NOT NULL, name TEXT NOT NULL, owner TEXT NOT NULL, species TEXT NOT NULL, element TEXT NOT NULL, secondary TEXT, share INTEGER NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS accounts (email TEXT PRIMARY KEY, salt TEXT NOT NULL, password_hash TEXT NOT NULL, progress TEXT NOT NULL DEFAULT "{}")')
    c.execute('CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY, email TEXT NOT NULL, expires INTEGER NOT NULL)')
    return c
def tokenhash(t): return hashlib.sha256(t.encode()).hexdigest()
def clean(v):
    if not isinstance(v,str): raise ValueError('Invalid name')
    v=''.join(ch for ch in v if ch.isprintable()).strip()
    if not 1<=len(v)<=24: raise ValueError('Names must contain 1–24 characters')
    return v
def calculate(days):
    if not isinstance(days,dict) or set(days)!=set(map(str,range(1,25))): raise ValueError('Complete all 24 days first')
    t=dict.fromkeys(ANIMALS,0); e=dict.fromkeys(ELEMENTS,0); tr={}; er={}
    for day in range(1,25):
        rec=days[str(day)]
        if not isinstance(rec,dict) or rec.get('fed') is not True: raise ValueError('Every offering must be fed')
        a=rec.get('answers')
        if not isinstance(a,list) or len(a)!=3 or any(type(v)!=int for v in a): raise ValueError('Invalid answers')
        for j,idx in enumerate(a):
            if not 0<=idx<4: raise ValueError('Invalid answer')
            k=QUIZZES[day-1]['questions'][j]['options'][idx]['stat']
            if k in t: t[k]+=1;tr[k]=day*3+j
            elif k in e: e[k]+=1;er[k]=day*3+j
            else: raise ValueError('Invalid stat')
    ar=sorted(t,key=lambda k:(t[k],tr.get(k,0)),reverse=True);el=sorted(e,key=lambda k:(e[k],er.get(k,0)),reverse=True)
    return ar[0],el[0],el[1] if e[el[1]] else None
def password_hash(password,salt): return hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),600000).hex()
def initial_state(): return {'nickname':'','eggName':'','adopted':False,'days':{},'pet':None,'share':False,'token':None}
def validate_state(st):
    if not isinstance(st,dict) or not isinstance(st.get('days'),dict): raise ValueError('Invalid progress')
    if len(st['days'])>24: raise ValueError('Too many days')
    today=date(); maxday=0 if today<'2026-12-01' else 25 if today>='2026-12-25' else int(today[-2:])
    for day,rec in st['days'].items():
        if day not in map(str,range(1,min(maxday,24)+1)): raise ValueError('Future days are locked')
        if not isinstance(rec,dict): raise ValueError('Invalid day')
        answers=rec.get('answers'); fed=rec.get('fed')
        if not isinstance(answers,list) or len(answers)>3 or any(type(a)!=int or a not in range(4) for a in answers) or type(fed)!=bool or (fed and len(answers)!=3): raise ValueError('Invalid answers')
        orders=rec.get('orders')
        if orders is not None and (not isinstance(orders,list) or len(orders)!=3 or any(not isinstance(o,list) or sorted(o)!=[0,1,2,3] for o in orders)): raise ValueError('Invalid answer order')
    if st.get('pet'):
        if maxday<25: raise ValueError('Hatching is locked')
        species,element,secondary=calculate(st['days']); pet=st['pet']
        if not isinstance(pet,dict) or (pet.get('species'),pet.get('element'),pet.get('secondary'))!=(species,element,secondary): raise ValueError('Invalid hatchling')
        clean(pet.get('name'));clean(pet.get('owner'))
    if st.get('adopted'): clean(st.get('nickname'));clean(st.get('eggName'))
    return st
attempts={}; lock=threading.Lock()
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs): super().__init__(*args,directory=str(ROOT),**kwargs)
    def json_response(self,data,status=200):
        b=json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(b)
    def payload(self):
        n=int(self.headers.get('Content-Length','0'))
        if not 0<n<=32768: raise ValueError('Invalid request size')
        data=json.loads(self.rfile.read(n))
        if not isinstance(data,dict): raise ValueError('Invalid request')
        return data
    def account_email(self,c):
        auth=self.headers.get('Authorization','')
        if not auth.startswith('Bearer ') or len(auth)>200: return None
        row=c.execute('SELECT email FROM sessions WHERE token_hash=? AND expires>?',(tokenhash(auth[7:]),int(time.time()))).fetchone()
        return row[0] if row else None
    def do_PUT(self):
        if self.path!='/api/progress': return self.send_error(404)
        try:
            st=validate_state(self.payload().get('state'))
            with db() as c:
                email=self.account_email(c)
                if not email:return self.json_response({'error':'Sign in again'},401)
                c.execute('UPDATE accounts SET progress=? WHERE email=?',(json.dumps(st,ensure_ascii=False),email))
            return self.json_response({'ok':True})
        except (ValueError,TypeError,KeyError,IndexError) as e:return self.json_response({'error':str(e)},400)
    def account_post(self):
        try:
            d=self.payload();email=d.get('email','');password=d.get('password','')
            if not isinstance(email,str) or not isinstance(password,str): raise ValueError('Invalid account details')
            email=email.strip().lower()
            if len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or not 8<=len(password)<=128: raise ValueError('Enter a valid email and a password of 8–128 characters')
            now=time.time();key=self.client_address[0]
            with lock:
                recent=[t for t in attempts.get(key,[]) if now-t<60]
                if len(recent)>=12:return self.json_response({'error':'Too many attempts. Try again in a minute.'},429)
                attempts[key]=recent+[now]
            with db() as c:
                row=c.execute('SELECT salt,password_hash,progress FROM accounts WHERE email=?',(email,)).fetchone()
                if self.path.endswith('/register'):
                    if row:return self.json_response({'error':'An account already exists. Sign in instead.'},409)
                    salt=secrets.token_hex(16);st=initial_state();c.execute('INSERT INTO accounts VALUES (?,?,?,?)',(email,salt,password_hash(password,salt),json.dumps(st)))
                else:
                    salt=row[0] if row else '0'*32;ph=password_hash(password,salt)
                    if not row or not hmac.compare_digest(ph,row[1]):return self.json_response({'error':'Email or password is incorrect.'},401)
                    st=json.loads(row[2])
                session=secrets.token_urlsafe(32);c.execute('DELETE FROM sessions WHERE expires<=?',(int(now),));c.execute('INSERT INTO sessions VALUES (?,?,?)',(tokenhash(session),email,int(now)+30*86400))
            return self.json_response({'session':session,'state':st})
        except (ValueError,TypeError,sqlite3.IntegrityError) as e:return self.json_response({'error':'Unable to create account. Check your details.'},400)
    def do_GET(self):
        path=self.path.split('?')[0]
        if path=='/api/status': return self.json_response({'ok':True,'date':date()})
        if path=='/api/progress':
            with db() as c:
                email=self.account_email(c)
                if not email:return self.json_response({'error':'Sign in again'},401)
                st=json.loads(c.execute('SELECT progress FROM accounts WHERE email=?',(email,)).fetchone()[0])
            return self.json_response({'email':email,'state':st})
        if path=='/api/pets':
            with db() as c: rows=c.execute('SELECT id,name,owner,species,element,secondary FROM pets WHERE share=1 ORDER BY id').fetchall()
            return self.json_response({'pets':[dict(zip(('id','name','owner','species','element','secondary'),r)) for r in rows]})
        if path in ('/','/index.html','/style.css','/assets.js','/quizzes.js','/game.js'): return super().do_GET()
        return self.send_error(404)
    def do_POST(self):
        if self.path in ('/api/account/register','/api/account/login'):return self.account_post()
        if self.path=='/api/logout':
            with db() as c:
                auth=self.headers.get('Authorization','')
                if auth.startswith('Bearer '):c.execute('DELETE FROM sessions WHERE token_hash=?',(tokenhash(auth[7:]),))
            return self.json_response({'ok':True})
        if self.path!='/api/pet' : return self.send_error(404)
        try:
            with db() as c:
                if not self.account_email(c):return self.json_response({'error':'Sign in to share your pet'},401)
            if date()<'2026-12-25': return self.json_response({'error':'Hatching opens December 25, Thailand time.'},403)
            d=self.payload();species,element,secondary=calculate(d.get('days')); name=clean(d.get('name'));owner=clean(d.get('nickname'));share=int(d.get('share') is True);token=d.get('token')
            if token is not None and (not isinstance(token,str) or len(token)!=43): raise ValueError('Invalid token')
            with db() as c:
                if token:
                    row=c.execute('SELECT id FROM pets WHERE token_hash=?',(tokenhash(token),)).fetchone()
                    if not row: return self.json_response({'error':'Pet ownership token not found'},403)
                    pid=row[0];c.execute('UPDATE pets SET name=?,owner=?,species=?,element=?,secondary=?,share=? WHERE id=?',(name,owner,species,element,secondary,share,pid))
                else:
                    token=secrets.token_urlsafe(32);pid=secrets.token_hex(12);c.execute('INSERT INTO pets VALUES(?,?,?,?,?,?,?,?)',(pid,tokenhash(token),name,owner,species,element,secondary,share))
            return self.json_response({'id':pid,'token':token})
        except (ValueError,TypeError,KeyError,IndexError) as e: return self.json_response({'error':str(e)},400)
    def do_DELETE(self):
        if self.path!='/api/pet': return self.send_error(404)
        try:
            t=self.payload().get('token')
            if not isinstance(t,str) or len(t)!=43: raise ValueError('Invalid token')
            with db() as c: c.execute('DELETE FROM pets WHERE token_hash=?',(tokenhash(t),))
            return self.json_response({'ok':True})
        except (ValueError,TypeError) as e: return self.json_response({'error':str(e)},400)
if __name__=='__main__':
    with db(): pass
    port=int(os.environ.get('PORT','8000'))
    print(f'Christmas Hatchlings: http://localhost:{port}',flush=True)
    ThreadingHTTPServer((os.environ.get('HOST','127.0.0.1'),port),Handler).serve_forever()
