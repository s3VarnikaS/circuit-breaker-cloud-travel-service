import time
from common import db,pwd
for _ in range(30):
 try:
  with db() as c:
   with c.cursor() as q:
    for u,p,r in [('varnika','traveler-pass','traveler'),('admin','admin-pass','admin')]: q.execute('insert into users(username,password_hash,role) values(%s,%s,%s) on conflict(username) do nothing',(u,pwd.hash(p),r))
  print('seeded'); break
 except Exception as e: print(e); time.sleep(2)
