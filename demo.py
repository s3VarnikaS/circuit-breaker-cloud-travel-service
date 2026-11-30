import requests,time,uuid
B='http://localhost:8000'
def login(u,p): return requests.post(B+'/auth/login',json={'username':u,'password':p}).json()['access_token']
t=login('varnika','traveler-pass'); a=login('admin','admin-pass'); TH={'Authorization':'Bearer '+t}; AH={'Authorization':'Bearer '+a}
print('NORMAL SEARCH',requests.get(B+'/trips/search?from=DEL&to=GOI',headers=TH).json())
k=str(uuid.uuid4()); body={'flight_id':'FL-101','hotel_id':'HT-201','amount':10700}
r=requests.post(B+'/bookings',headers={**TH,'Idempotency-Key':k},json=body); print('BOOK',r.status_code,r.json())
print('IDEMPOTENT',requests.post(B+'/bookings',headers={**TH,'Idempotency-Key':k},json=body).json())
print('CHAOS HOTELS',requests.post(B+'/admin/chaos/hotels',headers=AH,json={'mode':'down'}).json())
for i in range(4):
 s=time.perf_counter(); rr=requests.get(B+'/trips/search?from=DEL&to=GOI',headers=TH); print('SEARCH',i+1,rr.status_code,round((time.perf_counter()-s)*1000,1),'ms',rr.json())
print('BREAKERS',requests.get(B+'/breakers',headers=AH).json())
print('Restore hotels and wait 31s...'); requests.post(B+'/admin/chaos/hotels',headers=AH,json={'mode':'ok'}); time.sleep(31)
print('PROBE',requests.get(B+'/trips/search?from=DEL&to=GOI',headers=TH).json()); print('BREAKERS',requests.get(B+'/breakers',headers=AH).json()); print('METRICS',requests.get(B+'/metrics',headers=AH).json())
