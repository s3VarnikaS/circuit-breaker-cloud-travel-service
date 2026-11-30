import os,time,httpx
from common import rdb,db,log
FAILURE_THRESHOLD=int(os.getenv('FAILURE_THRESHOLD','3')); OPEN_TIMEOUT=int(os.getenv('OPEN_TIMEOUT','30')); CALL_TIMEOUT=float(os.getenv('CALL_TIMEOUT','2'))
class CircuitOpen(Exception): pass
class CircuitBreaker:
 def __init__(self,name): self.name=name; self.r=rdb(); self.k=f'cb:{name}'
 def state(self): return self.r.hget(self.k,'state') or 'CLOSED'
 def _event(self,a,b,reason):
  with db() as c:
   with c.cursor() as x:x.execute('insert into breaker_events(dependency,from_state,to_state,reason) values(%s,%s,%s,%s)',(self.name,a,b,reason))
  log('breaker_state_change',dependency=self.name,from_state=a,to_state=b,reason=reason)
 def _set(self,s,reason):
  old=self.state(); self.r.hset(self.k,mapping={'state':s,'failures':0 if s=='CLOSED' else self.r.hget(self.k,'failures') or 0})
  if s=='OPEN': self.r.hset(self.k,'opened_at',time.time())
  if old!=s:self._event(old,s,reason)
 def current(self):
  s=self.state()
  if s=='OPEN' and time.time()-float(self.r.hget(self.k,'opened_at') or 0)>=OPEN_TIMEOUT:
   self._set('HALF_OPEN','open timeout elapsed'); s='HALF_OPEN'
  return s
 def call(self,method,url,**kwargs):
  s=self.current()
  if s=='OPEN': raise CircuitOpen(self.name)
  start=time.perf_counter(); outcome='SUCCESS'
  try:
   resp=httpx.request(method,url,timeout=CALL_TIMEOUT,**kwargs)
   if resp.status_code>=500: raise RuntimeError(f'HTTP {resp.status_code}')
   self.r.hset(self.k,'failures',0)
   if s=='HALF_OPEN': self._set('CLOSED','probe succeeded')
   return resp
  except Exception:
   outcome='FAILED'; n=int(self.r.hincrby(self.k,'failures',1))
   if s=='HALF_OPEN' or n>=FAILURE_THRESHOLD:self._set('OPEN','dependency failure threshold reached')
   raise
  finally:
   ms=(time.perf_counter()-start)*1000
   with db() as c:
    with c.cursor() as x:x.execute('insert into dependency_calls(dependency,outcome,latency_ms,breaker_state) values(%s,%s,%s,%s)',(self.name,outcome,ms,self.state()))
