import os, json, logging, time
import psycopg2, redis, jwt
from passlib.context import CryptContext
from fastapi import HTTPException, Header

DB_URL=os.getenv('DATABASE_URL','postgresql://ct:ctpass@db:5432/ct')
REDIS_URL=os.getenv('REDIS_URL','redis://redis:6379/0')
JWT_SECRET=os.getenv('JWT_SECRET','change-me')
pwd=CryptContext(schemes=['bcrypt'],deprecated='auto')

def db(): return psycopg2.connect(DB_URL)
def rdb(): return redis.Redis.from_url(REDIS_URL,decode_responses=True)
def log(event, **kw): print(json.dumps({'ts':time.time(),'event':event,**kw}),flush=True)
def make_token(user,role): return jwt.encode({'sub':user,'role':role,'exp':int(time.time())+900},JWT_SECRET,algorithm='HS256')
def auth(authorization: str|None=Header(None), role=None):
    if not authorization or not authorization.startswith('Bearer '): raise HTTPException(401,'Missing token')
    try: p=jwt.decode(authorization[7:],JWT_SECRET,algorithms=['HS256'])
    except Exception: raise HTTPException(401,'Invalid token')
    if role and p.get('role')!=role: raise HTTPException(403,'Forbidden')
    return p
