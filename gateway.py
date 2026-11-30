import os,time,json,statistics,httpx
from fastapi import FastAPI,Depends,HTTPException,Header,Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from common import db,rdb,pwd,make_token,auth,log
from breaker import CircuitBreaker,CircuitOpen
app=FastAPI(title='Circuit-Breaker Cloud Travel Gateway')
app.mount('/static',StaticFiles(directory='static'),name='static')
@app.get('/',include_in_schema=False)
def frontend(): return FileResponse('static/index.html')
URLS={'flights':os.getenv('FLIGHTS_URL','http://flights:8000'),'hotels':os.getenv('HOTELS_URL','http://hotels:8000'),'payments':os.getenv('PAYMENTS_URL','http://payments:8000')}
CB={k:CircuitBreaker(k) for k in URLS}; CACHE_TTL=int(os.getenv('CACHE_TTL','600'))
class Login(BaseModel): username:str; password:str
class BookingIn(BaseModel): flight_id:str; hotel_id:str; amount:float
class Chaos(BaseModel): mode:str
def traveler(a=Header(None,alias='Authorization')): return auth(a,'traveler')
def admin(a=Header(None,alias='Authorization')): return auth(a,'admin')
@app.post('/auth/login')
def login(x:Login):
 with db() as c:
  with c.cursor() as q:q.execute('select password_hash,role from users where username=%s',(x.username,)); row=q.fetchone()
 if not row or not pwd.verify(x.password,row[0]): raise HTTPException(401,'Bad credentials')
 return {'access_token':make_token(x.username,row[1]),'token_type':'bearer','expires_in':900}
def dep(name,method,path,**kw): return CB[name].call(method,URLS[name]+path,**kw).json()
@app.get('/trips/search')
def search(from_:str=Query('DEL',alias='from'),to:str='GOI',u=Depends(traveler)):
 key=f'search:{from_}:{to}'; cached=rdb().get(key); stale=False
 try: f=dep('flights','GET','/flights',params={'from_':from_,'to':to})
 except Exception:
  if not cached: raise HTTPException(503,'Flights unavailable and no cache')
  f=json.loads(cached)['flights']; stale=True
 try: h=dep('hotels','GET','/hotels',params={'city':to})
 except Exception:
  if not cached: raise HTTPException(503,'Hotels unavailable and no cache')
  h=json.loads(cached)['hotels']; stale=True
 out={'flights':f,'hotels':h,'stale':stale}
 if not stale:rdb().setex(key,CACHE_TTL,json.dumps(out))
 return out
@app.post('/bookings',status_code=201)
def booking(x:BookingIn,idempotency_key:str=Header(...,alias='Idempotency-Key'),u=Depends(traveler)):
 with db() as c:
  with c.cursor() as q:
   q.execute('select id,flight_id,hotel_id,amount,status from bookings where idempotency_key=%s',(idempotency_key,)); old=q.fetchone()
   if old:return dict(zip(['id','flight_id','hotel_id','amount','status'],old))
   q.execute('select id from users where username=%s',(u['sub'],)); uid=q.fetchone()[0]
   q.execute("insert into bookings(user_id,idempotency_key,flight_id,hotel_id,amount,status) values(%s,%s,%s,%s,%s,'PENDING_PAYMENT') returning id",(uid,idempotency_key,x.flight_id,x.hotel_id,x.amount)); bid=q.fetchone()[0]
 status='PENDING_PAYMENT'
 try:
  dep('payments','POST','/charge',json={'booking_id':bid,'amount':x.amount}); status='CONFIRMED'
  with db() as c:
   with c.cursor() as q:q.execute("insert into payments(booking_id,amount,status) values(%s,%s,'CHARGED')",(bid,x.amount))
 except Exception: pass
 with db() as c:
  with c.cursor() as q:q.execute('update bookings set status=%s where id=%s',(status,bid))
 from fastapi.responses import JSONResponse
 return JSONResponse(status_code=201 if status=='CONFIRMED' else 202,content={'id':bid,'status':status,'amount':x.amount})
@app.get('/bookings')
def bookings(u=Depends(traveler)):
 with db() as c:
  with c.cursor() as q:q.execute('select b.id,b.flight_id,b.hotel_id,b.amount,b.status,b.created from bookings b join users u on u.id=b.user_id where u.username=%s order by b.id',(u['sub'],)); rows=q.fetchall()
 return [{'id':r[0],'flight_id':r[1],'hotel_id':r[2],'amount':float(r[3]),'status':r[4],'created':str(r[5])} for r in rows]
@app.get('/bookings/{bid}')
def get_booking(bid:int,u=Depends(traveler)):
 rows=bookings(u); found=next((x for x in rows if x['id']==bid),None)
 if not found:raise HTTPException(404,'Not found')
 return found
@app.post('/bookings/{bid}/retry-payment',status_code=201)
def retry(bid:int,u=Depends(traveler)):
 with db() as c:
  with c.cursor() as q:q.execute('select amount,status from bookings where id=%s',(bid,)); row=q.fetchone()
 if not row:raise HTTPException(404,'Not found')
 if row[1]=='CONFIRMED':return {'id':bid,'status':'CONFIRMED','already_paid':True}
 try:dep('payments','POST','/charge',json={'booking_id':bid,'amount':float(row[0])})
 except Exception:raise HTTPException(503,'Payment still unavailable')
 with db() as c:
  with c.cursor() as q:
   q.execute("insert into payments(booking_id,amount,status) select %s,%s,'CHARGED' where not exists(select 1 from payments where booking_id=%s and status='CHARGED')",(bid,row[0],bid)); q.execute("update bookings set status='CONFIRMED' where id=%s",(bid,))
 return {'id':bid,'status':'CONFIRMED'}
@app.get('/breakers')
def breakers(u=Depends(admin)): return {k:{'state':v.current(),'failures':int(rdb().hget(v.k,'failures') or 0)} for k,v in CB.items()}
@app.post('/admin/chaos/{dependency}')
def chaos(dependency:str,x:Chaos,u=Depends(admin)):
 if dependency not in URLS:raise HTTPException(404,'Unknown dependency')
 return httpx.post(URLS[dependency]+'/chaos',json={'mode':x.mode},timeout=5).json()
@app.get('/events')
def events(u=Depends(admin)):
 with db() as c:
  with c.cursor() as q:q.execute('select id,ts,dependency,from_state,to_state,reason from breaker_events order by id desc limit 100'); b=q.fetchall(); q.execute('select id,ts,dependency,outcome,latency_ms,breaker_state from dependency_calls order by id desc limit 100'); d=q.fetchall()
 return {'breaker_events':[list(x) for x in b],'dependency_calls':[list(x) for x in d]}
@app.get('/metrics')
def metrics(u=Depends(admin)):
 with db() as c:
  with c.cursor() as q:q.execute('select outcome,latency_ms from dependency_calls'); rows=q.fetchall(); q.execute("select count(*) from breaker_events where to_state='OPEN'"); trips=q.fetchone()[0]; q.execute("select extract(epoch from (c.ts-o.ts))*1000 from breaker_events o join lateral (select ts from breaker_events where dependency=o.dependency and to_state='CLOSED' and ts>o.ts order by ts limit 1)c on true where o.to_state='OPEN'"); rec=[float(x[0]) for x in q.fetchall()]
 lat=sorted(float(r[1]) for r in rows); p95=lat[max(0,int(len(lat)*.95)-1)] if lat else 0
 return {'successful':sum(r[0]=='SUCCESS' for r in rows),'failed':sum(r[0]=='FAILED' for r in rows),'fast_fail':sum(1 for k in CB if CB[k].state()=='OPEN'),'breaker_trips':trips,'retry_count':0,'avg_latency_ms':sum(lat)/len(lat) if lat else 0,'p95_latency_ms':p95,'recovery_time_ms':sum(rec)/len(rec) if rec else 0}
