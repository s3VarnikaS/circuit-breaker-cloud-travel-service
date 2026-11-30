import os,time
from fastapi import FastAPI,HTTPException
from pydantic import BaseModel
NAME=os.getenv('SERVICE_NAME','provider'); app=FastAPI(title=f'{NAME.title()} Service'); mode='ok'
class Chaos(BaseModel): mode:str
@app.get('/health')
def health(): return {'service':NAME,'mode':mode,'ok':mode=='ok'}
@app.post('/chaos')
def chaos(c:Chaos):
 global mode
 if c.mode not in ('ok','down','slow'): raise HTTPException(400,'mode must be ok/down/slow')
 mode=c.mode; return {'service':NAME,'mode':mode}
def disturb():
 if mode=='slow': time.sleep(3)
 if mode=='down': raise HTTPException(503,f'{NAME} unavailable')
@app.get('/flights')
def flights(from_:str='DEL',to:str='GOI'):
 disturb(); return {'items':[{'id':'FL-101','from':from_,'to':to,'price':6500}]}
@app.get('/hotels')
def hotels(city:str='GOI'):
 disturb(); return {'items':[{'id':'HT-201','city':city,'name':'Cloud Bay Hotel','price':4200}]}
class Charge(BaseModel): booking_id:int; amount:float
@app.post('/charge')
def charge(c:Charge):
 disturb(); return {'payment_id':f'PAY-{c.booking_id}','status':'CHARGED','amount':c.amount}
