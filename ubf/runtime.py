"""Motor local: SQLite, disparadores, ejecución auditable y correlación causal.
Los bots son declarativos; ningún dato recibido se evalúa como código.
"""
import hashlib
import json
import math
import random
import re
import sqlite3
import time
import uuid
from pathlib import Path
from contextlib import contextmanager

from . import actions as catalog
from . import ai, social
from .cron import Cron

IDENT = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}$")
MAX_DEPTH = 8
MAX_PAYLOAD = 65536
LEASE_SECONDS = 60
HEARTBEAT_SLICE = 0.5
CATALOG = ('http_check', 'csv_to_sqlite', 'backup', 'json_watch', 'file_watch', 'sqlite_report', 'notify', 'llm') + social.TYPES

class Cancelled(Exception):
    """El operador pidió cancelar la ejecución."""

class RunTimeout(Exception):
    """El intento superó timeout_seconds."""

def number(value, low, high):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high

def uid():
    return uuid.uuid4().hex

def dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)

def ident(value):
    if not isinstance(value, str) or not IDENT.fullmatch(value):
        raise ValueError(f"Identificador inválido: {value!r}")
    return value

def payload_check(payload):
    if not isinstance(payload, dict) or len(dump(payload).encode()) > MAX_PAYLOAD:
        raise ValueError("Payload debe ser objeto JSON de hasta 64 KiB")
    return payload

def load_bots(path):
    bots = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(bots, list):
        raise ValueError("Configuración debe ser una lista")
    seen = set()
    for bot in bots:
        key = ident(bot['id'])
        if key in seen: raise ValueError(f"Bot duplicado: {key}")
        seen.add(key)
        if not isinstance(bot.get('enabled', True), bool): raise ValueError("enabled debe ser booleano")
        triggers = bot['triggers']; actions = bot['actions']
        if not isinstance(triggers, list) or not triggers or not isinstance(actions, list) or not actions:
            raise ValueError("Se requieren disparadores y acciones")
        if len(actions) > 32 or len(triggers) > 16: raise ValueError("Demasiadas acciones o disparadores")
        if sum(t['type']=='interval' for t in triggers)>1: raise ValueError("Un intervalo por bot")
        if sum(t['type']=='cron' for t in triggers)>1: raise ValueError("Un cron por bot")
        timeout=bot.get('timeout_seconds')
        if timeout is not None and not number(timeout,1,86400): raise ValueError("timeout_seconds inválido")
        for t in triggers:
            if t['type']=='event':
                ident(t['event']); payload_check(t.get('where', {}))
            elif t['type']=='interval':
                if type(t['seconds']) is not int or not 1<=t['seconds']<=31536000: raise ValueError("Intervalo inválido")
            elif t['type']=='cron':
                Cron(t['expr'], t.get('timezone','UTC')).next_after(time.time())
                if t.get('misfire','fire_once') not in ('fire_once','skip'): raise ValueError("misfire debe ser fire_once o skip")
                if not number(t.get('grace_seconds',120),1,86400): raise ValueError("grace_seconds inválido")
            elif t['type']!='manual': raise ValueError("Disparador no soportado")
        for a in actions:
            if a['type']=='write_json': ident(a['name'])
            elif a['type']=='emit':
                ident(a['event']); payload_check(a.get('payload', {}))
                mapping=a.get('copy_fields',{})
                if not isinstance(mapping,dict) or len(mapping)>32: raise ValueError('copy_fields inválido')
                for dst,src in mapping.items(): ident(dst); ident(src)
            elif a['type']=='log':
                if not isinstance(a['message'], str) or len(a['message'])>1000: raise ValueError("Mensaje inválido")
            elif a['type']=='wait':
                if not number(a['seconds'],0,3600): raise ValueError("Espera inválida")
            elif a['type'] in CATALOG: catalog.validate(a, ident)
            else: raise ValueError("Acción no soportada")
        if any(a['type']=='youtube_like' for a in actions) and any(t['type']!='manual' for t in triggers):
            raise ValueError("youtube_like solo admite disparador manual: YouTube exige que el me gusta lo inicie una persona")
        retry=bot.get('retry', {}); m=retry.get('max_attempts', 1); d=retry.get('delay_seconds', 5)
        if type(m) is not int or not 1<=m<=10 or type(d) is not int or not 1<=d<=86400: raise ValueError("Política de reintento inválida")
        if not number(retry.get('backoff',1),1,10) or not number(retry.get('jitter',0),0,1) or not number(retry.get('max_delay_seconds',86400),1,86400): raise ValueError("Política de reintento inválida")
    return {b['id']:b for b in bots}

SCHEMA = '''
CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, type TEXT NOT NULL, source TEXT NOT NULL, payload TEXT NOT NULL, correlation_id TEXT NOT NULL, parent_id TEXT, depth INTEGER NOT NULL, created REAL NOT NULL);
CREATE INDEX IF NOT EXISTS events_correlation ON events(correlation_id);
CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, bot_id TEXT NOT NULL, event_id TEXT NOT NULL REFERENCES events(id), definition TEXT NOT NULL, status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, available REAL NOT NULL, lease_until REAL, owner TEXT, error TEXT, created REAL NOT NULL, updated REAL NOT NULL, UNIQUE(bot_id,event_id));
CREATE INDEX IF NOT EXISTS runs_pending ON runs(status,available);
CREATE TABLE IF NOT EXISTS steps(run_id TEXT NOT NULL REFERENCES runs(id), idx INTEGER NOT NULL, action TEXT NOT NULL, result TEXT NOT NULL, completed REAL NOT NULL, PRIMARY KEY(run_id,idx));
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, ts REAL NOT NULL, run_id TEXT, event_id TEXT, kind TEXT NOT NULL, detail TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS schedules(bot_id TEXT PRIMARY KEY, seconds INTEGER NOT NULL, next_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS cron_schedules(bot_id TEXT PRIMARY KEY, spec TEXT NOT NULL, next_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS checks(bot_id TEXT NOT NULL, url TEXT NOT NULL, ok INTEGER NOT NULL, PRIMARY KEY(bot_id,url));
CREATE TABLE IF NOT EXISTS snapshots(bot_id TEXT NOT NULL, source TEXT NOT NULL, files TEXT NOT NULL, PRIMARY KEY(bot_id,source));
CREATE TABLE IF NOT EXISTS outbound(bot_id TEXT NOT NULL, kind TEXT NOT NULL, key TEXT NOT NULL, done INTEGER NOT NULL, ts REAL NOT NULL, PRIMARY KEY(bot_id,kind,key));
CREATE TABLE IF NOT EXISTS controls(bot_id TEXT PRIMARY KEY, enabled INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS captured_files(path TEXT NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(path,digest));
'''

class Ledger:
    """Registro de acciones hacia afuera: se anota antes de llamar, para aplicar el tope diario y no repetir."""
    def __init__(self,rt,bot_id,kind):
        self.rt=rt; self.scope=(bot_id,kind); self.key=None
    def claim(self,key,max_per_day):
        self.key=hashlib.sha256(key.encode()).hexdigest()
        with self.rt.tx():
            row=self.rt.db.execute('SELECT done FROM outbound WHERE bot_id=? AND kind=? AND key=?',(*self.scope,self.key)).fetchone()
            if row: return 'done' if row[0] else 'pending'
            now=self.rt.clock()
            used=self.rt.db.execute('SELECT count(*) FROM outbound WHERE bot_id=? AND kind=? AND ts>?',(*self.scope,now-86400)).fetchone()[0]
            if used>=max_per_day: return 'limit'
            self.rt.db.execute('INSERT INTO outbound VALUES(?,?,?,0,?)',(*self.scope,self.key,now))
            return 'new'
    def done(self):
        with self.rt.tx(): self.rt.db.execute('UPDATE outbound SET done=1 WHERE bot_id=? AND kind=? AND key=?',(*self.scope,self.key))
    def release(self):
        with self.rt.tx(): self.rt.db.execute('DELETE FROM outbound WHERE bot_id=? AND kind=? AND key=? AND done=0',(*self.scope,self.key))

class Runtime:
    def __init__(self, root, config, clock=time.time):
        self.root=Path(root).resolve(); self.root.mkdir(parents=True,exist_ok=True)
        self.artifacts=self.root/'artifacts'; self.artifacts.mkdir(exist_ok=True)
        self.inbox=self.root/'inbox'; self.inbox.mkdir(exist_ok=True)
        self.data=self.root/'data'; self.data.mkdir(exist_ok=True)
        self.bots=load_bots(config); self.clock=clock; self.sleep=time.sleep; self.random=random.random
        self.db=sqlite3.connect(self.root/'runtime.db',timeout=15,isolation_level=None)
        self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON'); self.db.execute('PRAGMA journal_mode=WAL'); self.db.executescript(SCHEMA)
        with self.tx():
            # Migración desde 0.1: la columna se agrega dentro de la transacción, segura con varios procesos.
            if 'cancel_requested' not in [c['name'] for c in self.db.execute('PRAGMA table_info(runs)')]:
                self.db.execute('ALTER TABLE runs ADD COLUMN cancel_requested INTEGER NOT NULL DEFAULT 0')
            for b in self.bots.values():
                for t in b['triggers']:
                    if t['type']=='cron':
                        tz=t.get('timezone','UTC'); spec=dump([t['expr'],tz])
                        self.db.execute('INSERT INTO cron_schedules VALUES(?,?,?) ON CONFLICT(bot_id) DO UPDATE SET next_at=CASE WHEN spec!=excluded.spec THEN excluded.next_at ELSE next_at END, spec=excluded.spec',(b['id'],spec,Cron(t['expr'],tz).next_after(self.clock())))
                    if t['type']=='interval':
                        self.db.execute('INSERT INTO schedules VALUES(?,?,?) ON CONFLICT(bot_id) DO UPDATE SET next_at=CASE WHEN seconds!=excluded.seconds THEN excluded.next_at ELSE next_at END, seconds=excluded.seconds',(b['id'],t['seconds'],self.clock()+t['seconds']))
    def close(self): self.db.close()
    @contextmanager
    def tx(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK'); raise
    def audit(self,kind,detail,run=None,event=None):
        self.db.execute('INSERT INTO audit(ts,run_id,event_id,kind,detail) VALUES(?,?,?,?,?)',(self.clock(),run,event,kind,dump(detail)))
    def enabled(self,b):
        row=self.db.execute('SELECT enabled FROM controls WHERE bot_id=?',(b['id'],)).fetchone()
        return b.get('enabled',True) and (row is None or bool(row[0]))
    def control(self,bot_id,enabled):
        if bot_id not in self.bots: raise ValueError('Bot desconocido')
        with self.tx():
            self.db.execute('INSERT INTO controls VALUES(?,?) ON CONFLICT(bot_id) DO UPDATE SET enabled=excluded.enabled',(bot_id,int(enabled)))
            self.audit('bot.control',{'bot':bot_id,'enabled':enabled})
    def enqueue(self,b,event_id):
        now=self.clock(); rid=uid()
        cursor=self.db.execute('INSERT OR IGNORE INTO runs(id,bot_id,event_id,definition,status,available,created,updated) VALUES(?,?,?,?,?,?,?,?)',(rid,b['id'],event_id,dump(b),'queued',now,now,now))
        if cursor.rowcount: self.audit('run.queued',{'bot':b['id']},rid,event_id)
    def _event(self,event_type,payload,source,event_id=None,parent_id=None,correlation_id=None,target=None):
        ident(event_type); ident(source); payload_check(payload)
        eid=ident(event_id or uid()); depth=0
        if parent_id:
            parent=self.db.execute('SELECT * FROM events WHERE id=?',(parent_id,)).fetchone()
            if not parent: raise ValueError('Evento padre no existe')
            depth=parent['depth']+1; correlation_id=parent['correlation_id']
        if depth>MAX_DEPTH: raise ValueError('Límite de profundidad causal alcanzado')
        correlation_id=ident(correlation_id or eid)
        prior=self.db.execute('SELECT * FROM events WHERE id=?',(eid,)).fetchone()
        if prior:
            if (prior['type'],prior['payload'],prior['source'],prior['parent_id'],prior['correlation_id'])!=(event_type,dump(payload),source,parent_id,correlation_id): raise ValueError('ID de evento reutilizado con datos distintos')
            return eid
        self.db.execute('INSERT INTO events VALUES(?,?,?,?,?,?,?,?)',(eid,event_type,source,dump(payload),correlation_id,parent_id,depth,self.clock()))
        self.audit('event.captured',{'type':event_type,'source':source},event=eid)
        for b in self.bots.values():
            if not self.enabled(b): continue
            if target is not None:
                matched=b['id']==target
            else:
                matched=any(t['type']=='event' and t['event']==event_type and all(k in payload and payload[k]==v for k,v in t.get('where',{}).items()) for t in b['triggers'])
            if matched: self.enqueue(b,eid)
        return eid
    def emit(self,event_type,payload,source='cli',event_id=None,correlation_id=None):
        with self.tx(): return self._event(event_type,payload,source,event_id,correlation_id=correlation_id)
    def manual(self,bot_id,payload):
        b=self.bots.get(bot_id)
        if not b or not self.enabled(b) or not any(t['type']=='manual' for t in b['triggers']): raise ValueError('Bot no habilitado para disparo manual')
        with self.tx(): return self._event('job.manual',payload,'manual',target=bot_id)
    def schedule(self):
        """Coalesce: una ejecución al detectar vencimiento, sin ráfaga de atrasos."""
        count=0; now=self.clock()
        with self.tx():
            for row in self.db.execute('SELECT * FROM schedules WHERE next_at<=?',(now,)).fetchall():
                b=self.bots.get(row['bot_id'])
                if not b or not any(t['type']=='interval' for t in b['triggers']): continue
                next_at=row['next_at']+(int((now-row['next_at'])//row['seconds'])+1)*row['seconds']
                self.db.execute('UPDATE schedules SET next_at=? WHERE bot_id=?',(next_at,b['id']))
                if self.enabled(b):
                    self._event('job.interval',{'scheduled_at':row['next_at']},'scheduler',target=b['id']); count+=1
            for row in self.db.execute('SELECT * FROM cron_schedules WHERE next_at<=?',(now,)).fetchall():
                b=self.bots.get(row['bot_id'])
                t=next((t for t in b['triggers'] if t['type']=='cron'),None) if b else None
                if not t: continue
                cron=Cron(t['expr'],t.get('timezone','UTC'))
                self.db.execute('UPDATE cron_schedules SET next_at=? WHERE bot_id=?',(cron.next_after(now),b['id']))
                if not self.enabled(b): continue
                late=now-row['next_at']
                if t.get('misfire','fire_once')=='skip' and late>t.get('grace_seconds',120):
                    self.audit('schedule.misfired',{'bot':b['id'],'scheduled_at':row['next_at']}); continue
                self._event('job.cron',{'scheduled_at':row['next_at']},'scheduler',target=b['id']); count+=1
        return count
    def scan_inbox(self):
        """Captura archivos JSON locales sin seguir enlaces ni ejecutar su contenido."""
        count=0
        for p in sorted(self.inbox.glob('*.json')):
            if p.is_symlink() or not p.is_file(): continue
            try:
                with p.open('rb') as f: raw=f.read(MAX_PAYLOAD+1)
                if len(raw)>MAX_PAYLOAD: raise ValueError('Archivo demasiado grande')
                digest=hashlib.sha256(raw).hexdigest(); value=json.loads(raw); payload_check(value)
                with self.tx():
                    if self.db.execute('INSERT OR IGNORE INTO captured_files VALUES(?,?)',(p.name,digest)).rowcount:
                        self._event('file.received',{'filename':p.name,'sha256':digest,'data':value},'inbox'); count+=1
            except (ValueError,OSError,RecursionError) as e:
                # Un archivo inválido no detiene los otros; el operador puede corregirlo.
                with self.tx(): self.audit('file.rejected',{'file':p.name,'error':str(e)})
        return count
    def _claim(self):
        now=self.clock()
        with self.tx():
            # Un fallo de proceso consume el intento; expirar un lease nunca deja un job bloqueado indefinidamente.
            for r in self.db.execute("SELECT * FROM runs WHERE status='running' AND lease_until<=?",(now,)).fetchall():
                max_a=json.loads(r['definition']).get('retry',{}).get('max_attempts',1)
                st='cancelled' if r['cancel_requested'] else 'failed' if r['attempts']>=max_a else 'queued'
                self.db.execute('UPDATE runs SET status=?,available=?,owner=NULL,lease_until=NULL,error=?,updated=? WHERE id=?',(st,now,'Lease expirado',now,r['id']))
                self.audit('run.lease_expired',{'status':st},r['id'],r['event_id'])
            for r in self.db.execute("SELECT * FROM runs WHERE status='queued' AND available<=? ORDER BY created,id",(now,)).fetchall():
                b=self.bots.get(r['bot_id'])
                if not b or not self.enabled(b): continue
                owner=uid(); self.db.execute("UPDATE runs SET status='running', attempts=attempts+1, owner=?,lease_until=?,updated=? WHERE id=?",(owner,now+LEASE_SECONDS,now,r['id']))
                self.audit('run.started',{'attempt':r['attempts']+1},r['id'],r['event_id'])
                return dict(self.db.execute('SELECT * FROM runs WHERE id=?',(r['id'],)).fetchone())
        return None
    def _heartbeat(self,run,deadline):
        """Renueva el lease y corta el intento si hay cancelación pedida o se agotó el tiempo."""
        with self.tx():
            row=self.db.execute('SELECT owner,status,cancel_requested FROM runs WHERE id=?',(run['id'],)).fetchone()
            if row['owner']!=run['owner'] or row['status']!='running': raise RuntimeError('Lease perdido')
            if row['cancel_requested']: raise Cancelled('Cancelada por el operador')
            if deadline is not None and self.clock()>=deadline: raise RunTimeout('Tiempo máximo del intento agotado')
            self.db.execute('UPDATE runs SET lease_until=? WHERE id=?',(self.clock()+LEASE_SECONDS,run['id']))
    def _wait(self,run,idx,seconds,deadline):
        if self.db.execute('SELECT 1 FROM steps WHERE run_id=? AND idx=?',(run['id'],idx)).fetchone(): return
        end=self.clock()+seconds
        while (left:=end-self.clock())>0:
            self.sleep(min(left,HEARTBEAT_SLICE))
            self._heartbeat(run,deadline)
    def _catalog(self,run,idx,action,event,deadline):
        """Ejecuta la parte larga de una acción del catálogo, fuera de la transacción."""
        if self.db.execute('SELECT 1 FROM steps WHERE run_id=? AND idx=?',(run['id'],idx)).fetchone(): return None
        last=self.clock()
        def beat():
            nonlocal last
            now=self.clock()
            if now-last>=HEARTBEAT_SLICE or (deadline is not None and now>=deadline):
                last=now; self._heartbeat(run,deadline)
        kind=action['type']; stem=f"{run['id']}-{idx}-{action.get('name',kind)}"
        if kind in ('http_check','json_watch'): result=getattr(catalog,kind)(action,beat)
        elif kind=='file_watch': result=catalog.file_watch(action,self.data,beat)
        elif kind=='notify': result=catalog.notify(action,event,self.artifacts,stem,beat)
        elif kind=='web_visit': result=social.web_visit(action,self.artifacts,stem,beat)
        elif kind=='mastodon_like': result=social.mastodon_like(action,self.artifacts,stem,beat,Ledger(self,run['bot_id'],kind))
        elif kind=='youtube_like': result=social.youtube_like(action,self.artifacts,stem,beat,Ledger(self,run['bot_id'],kind))
        elif kind=='whatsapp_notify': result=social.whatsapp_notify(action,event,f"{event['id']}:{idx}",self.artifacts,stem,beat,Ledger(self,run['bot_id'],kind))
        elif kind=='linkedin_post': result=social.linkedin_post(action,catalog.resolve(self.data,action['source']),self.artifacts,stem,beat,Ledger(self,run['bot_id'],kind))
        elif kind=='llm':
            source=catalog.resolve(self.data,action['source']) if 'source' in action else None
            result=ai.run(action,event,source,self.artifacts,stem,beat)
        else: result=getattr(catalog,kind)(action,self.data,self.artifacts,stem,beat)
        self._heartbeat(run,deadline)
        return result
    def _derived(self,run,idx,event,name,payload):
        eid=hashlib.sha256(f"{run['id']}:{idx}".encode()).hexdigest()
        return self._event(name,payload,'bot',event_id=eid,parent_id=event['id'])
    def _record_value(self,run,idx,action,event,result):
        """Como _record_check: avisa al entrar en la condición y al salir de ella."""
        key=(run['bot_id'],f"{action['url']}#{action['path']}:{action['op']}:{dump(action['value'])}")
        row=self.db.execute('SELECT ok FROM checks WHERE bot_id=? AND url=?',key).fetchone()
        ok=not result['alert']
        self.db.execute('INSERT INTO checks VALUES(?,?,?) ON CONFLICT(bot_id,url) DO UPDATE SET ok=excluded.ok',(*key,int(ok)))
        changed=result['alert'] if row is None else bool(row[0])!=ok
        name=action.get('emit_alert' if result['alert'] else 'emit_ok')
        if not changed or not name: return result
        return {**result,'event_id':self._derived(run,idx,event,name,{'path':action['path'],'value':result['value']})}
    def _record_files(self,run,idx,action,event,result):
        """Compara con la foto anterior. La primera pasada solo fija la línea base."""
        now=result['snapshot']; key=(run['bot_id'],action['source'])
        row=self.db.execute('SELECT files FROM snapshots WHERE bot_id=? AND source=?',key).fetchone()
        self.db.execute('INSERT INTO snapshots VALUES(?,?,?) ON CONFLICT(bot_id,source) DO UPDATE SET files=excluded.files',(*key,dump(now)))
        if row is None: return {'files':len(now),'baseline':True}
        before=json.loads(row[0])
        diff={'added':sorted(now.keys()-before.keys()),'modified':sorted(k for k in now.keys()&before.keys() if now[k]!=before[k]),'removed':sorted(before.keys()-now.keys())}
        out={'files':len(now),**{k:len(v) for k,v in diff.items()}}
        if 'emit' in action and any(diff.values()):
            payload={'source':action['source'],**{k:len(v) for k,v in diff.items()},**{k+'_files':[n[:300] for n in v[:40]] for k,v in diff.items()}}
            out['event_id']=self._derived(run,idx,event,action['emit'],payload)
        return out
    def _record_llm(self,run,idx,event,result):
        result=dict(result); emit=result.pop('_emit',None)
        if emit: result['event_id']=self._derived(run,idx,event,*emit)
        return result
    def _record_check(self,run,idx,action,event,result):
        """Guarda el último estado y emite solo cuando cambia (o si la primera observación es una caída)."""
        key=(run['bot_id'],action['url'])
        row=self.db.execute('SELECT ok FROM checks WHERE bot_id=? AND url=?',key).fetchone()
        self.db.execute('INSERT INTO checks VALUES(?,?,?) ON CONFLICT(bot_id,url) DO UPDATE SET ok=excluded.ok',(*key,int(result['ok'])))
        changed=(not result['ok']) if row is None else bool(row[0])!=result['ok']
        name=action.get('emit_up' if result['ok'] else 'emit_down')
        if not changed or not name: return result
        eid=hashlib.sha256(f"{run['id']}:{idx}".encode()).hexdigest()
        out={'url':action['url'],'status':result['status'],'error':result['error']}
        return {**result,'event_id':self._event(name,out,'bot',event_id=eid,parent_id=event['id'])}
    def _action(self,run,idx,action,event,prepared=None):
        # Transacción por acción; escritura de archivo usa nombre estable y replace atómico.
        with self.tx():
            current=self.db.execute('SELECT owner,status FROM runs WHERE id=?',(run['id'],)).fetchone()
            if current['owner']!=run['owner'] or current['status']!='running': raise RuntimeError('Lease perdido')
            if self.db.execute('SELECT 1 FROM steps WHERE run_id=? AND idx=?',(run['id'],idx)).fetchone(): return
            kind=action['type']
            if kind=='log': result={'message':action['message']}
            elif kind=='wait': result={'seconds':action['seconds']}
            elif kind=='http_check': result=self._record_check(run,idx,action,event,prepared)
            elif kind=='json_watch': result=self._record_value(run,idx,action,event,prepared)
            elif kind=='file_watch': result=self._record_files(run,idx,action,event,prepared)
            elif kind=='llm': result=self._record_llm(run,idx,event,prepared)
            elif kind in CATALOG: result=prepared
            elif kind=='write_json':
                name=f"{run['id']}-{idx}-{action['name']}.json"; path=self.artifacts/name; tmp=self.artifacts/(name+'.'+uid()+'.tmp')
                tmp.write_text(dump({'run_id':run['id'],'bot':run['bot_id'],'event':event}),encoding='utf-8'); tmp.replace(path)
                result={'artifact':name}
            elif kind=='emit':
                eid=hashlib.sha256(f"{run['id']}:{idx}".encode()).hexdigest()
                out=dict(action.get('payload',{}))
                for dst,src in action.get('copy_fields',{}).items():
                    if src in event['payload']: out[dst]=event['payload'][src]
                result={'event_id':self._event(action['event'],out,'bot',event_id=eid,parent_id=event['id'])}
            else: raise ValueError('Acción desconocida')
            self.db.execute('INSERT INTO steps VALUES(?,?,?,?,?)',(run['id'],idx,kind,dump(result),self.clock()))
            self.db.execute('UPDATE runs SET lease_until=?,updated=? WHERE id=?',(self.clock()+LEASE_SECONDS,self.clock(),run['id']))
            self.audit('step.completed',{'idx':idx,'action':kind,'result':result},run['id'],event['id'])
    def work(self,limit=100):
        if not 1<=limit<=10000: raise ValueError('Límite inválido')
        count=0
        for _ in range(limit):
            run=self._claim()
            if not run: break
            count+=1; b=json.loads(run['definition']); event=dict(self.db.execute('SELECT * FROM events WHERE id=?',(run['event_id'],)).fetchone()); event['payload']=json.loads(event['payload'])
            try:
                timeout=b.get('timeout_seconds'); deadline=None if timeout is None else self.clock()+timeout
                for idx,a in enumerate(b['actions']):
                    self._heartbeat(run,deadline)
                    if a['type']=='wait': self._wait(run,idx,a['seconds'],deadline)
                    if a['type'] in CATALOG: self._action(run,idx,a,event,self._catalog(run,idx,a,event,deadline))
                    else: self._action(run,idx,a,event)
                with self.tx():
                    if self.db.execute("UPDATE runs SET status='succeeded',owner=NULL,lease_until=NULL,error=NULL,updated=? WHERE id=? AND owner=?",(self.clock(),run['id'],run['owner'])).rowcount:
                        self.audit('run.succeeded',{},run['id'],event['id'])
            except Cancelled:
                with self.tx():
                    if self.db.execute("UPDATE runs SET status='cancelled',owner=NULL,lease_until=NULL,error=NULL,updated=? WHERE id=? AND owner=?",(self.clock(),run['id'],run['owner'])).rowcount:
                        self.audit('run.cancelled',{},run['id'],event['id'])
            except Exception as e:
                retry=b.get('retry',{}); delay=self.retry_delay(retry,run['attempts'])
                with self.tx():
                    row=self.db.execute('SELECT cancel_requested FROM runs WHERE id=?',(run['id'],)).fetchone()
                    st='cancelled' if row['cancel_requested'] else 'queued' if run['attempts']<retry.get('max_attempts',1) else 'failed'

                    if self.db.execute('UPDATE runs SET status=?,available=?,owner=NULL,lease_until=NULL,error=?,updated=? WHERE id=? AND owner=?',(st,self.clock()+delay,str(e),self.clock(),run['id'],run['owner'])).rowcount:
                        self.audit('run.error',{'status':st,'error':str(e)},run['id'],event['id'])
        return count
    def retry_delay(self,retry,attempt):
        delay=min(retry.get('delay_seconds',5)*retry.get('backoff',1)**(attempt-1),retry.get('max_delay_seconds',86400))
        return delay*(1-retry.get('jitter',0)*self.random())
    def cancel(self,rid):
        """Cancela de inmediato si está en cola; si está corriendo, deja la solicitud para el worker."""
        with self.tx():
            if self.db.execute("UPDATE runs SET status='cancelled',updated=? WHERE id=? AND status='queued'",(self.clock(),rid)).rowcount:
                self.audit('run.cancelled',{},rid); return 'cancelled'
            if self.db.execute("UPDATE runs SET cancel_requested=1,updated=? WHERE id=? AND status='running'",(self.clock(),rid)).rowcount:
                self.audit('run.cancel_requested',{},rid); return 'cancel_requested'
            raise ValueError('Solo se cancelan ejecuciones en cola o en curso')
    def dead_letters(self):
        return self.rows("SELECT id,bot_id,event_id,attempts,error,updated FROM runs WHERE status='failed' ORDER BY updated DESC LIMIT 100")
    def requeue(self,rid):
        """Devuelve a la cola una ejecución fallida; conserva los pasos ya completados."""
        with self.tx():
            now=self.clock()
            if not self.db.execute("UPDATE runs SET status='queued',attempts=0,cancel_requested=0,error=NULL,available=?,updated=? WHERE id=? AND status='failed'",(now,now,rid)).rowcount: raise ValueError('La ejecución no está en la DLQ')
            self.audit('run.requeued',{},rid)
    def discard(self,rid):
        with self.tx():
            if not self.db.execute("UPDATE runs SET status='discarded',updated=? WHERE id=? AND status='failed'",(self.clock(),rid)).rowcount: raise ValueError('La ejecución no está en la DLQ')
            self.audit('run.discarded',{},rid)
    def tick(self): return {'scheduled':self.schedule(),'files':self.scan_inbox(),'executed':self.work()}
    def rows(self,sql,args=()): return [dict(r) for r in self.db.execute(sql,args)]
    def status(self):
        return {'bots':[{'id':b['id'],'enabled':self.enabled(b),'triggers':b['triggers']} for b in self.bots.values()], 'runs':self.rows('SELECT id,bot_id,event_id,status,attempts,error,created,updated FROM runs ORDER BY created DESC LIMIT 100'),'schedules':self.rows('SELECT * FROM schedules'),'cron':self.rows('SELECT * FROM cron_schedules')}
    def trace(self,correlation_id):
        return {'events':self.rows('SELECT * FROM events WHERE correlation_id=? ORDER BY created,rowid',(correlation_id,)), 'runs':self.rows('SELECT r.id,r.bot_id,r.event_id,r.status,r.attempts,r.error FROM runs r JOIN events e ON r.event_id=e.id WHERE e.correlation_id=? ORDER BY r.created,r.rowid',(correlation_id,)), 'actions':self.rows('SELECT s.* FROM steps s JOIN runs r ON s.run_id=r.id JOIN events e ON r.event_id=e.id WHERE e.correlation_id=? ORDER BY s.completed,s.rowid',(correlation_id,)), 'audit':self.rows('SELECT a.* FROM audit a LEFT JOIN runs r ON a.run_id=r.id JOIN events e ON e.id=COALESCE(a.event_id,r.event_id) WHERE e.correlation_id=? ORDER BY a.id',(correlation_id,))}
