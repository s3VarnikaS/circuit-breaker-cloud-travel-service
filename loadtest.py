import requests,time,concurrent.futures,statistics
URL='http://localhost:8000'
t=requests.post(URL+'/auth/login',json={'username':'varnika','password':'traveler-pass'}).json()['access_token']; H={'Authorization':'Bearer '+t}
def one(_):
 s=time.perf_counter()
 try:r=requests.get(URL+'/trips/search?from=DEL&to=GOI',headers=H,timeout=10); ok=r.ok
 except:ok=False
 return (time.perf_counter()-s)*1000,ok
for n,c in [(100,5),(500,25),(1000,100)]:
 s=time.perf_counter()
 with concurrent.futures.ThreadPoolExecutor(max_workers=c) as ex: out=list(ex.map(one,range(n)))
 lat=sorted(x[0] for x in out); dur=time.perf_counter()-s
 print({'requests':n,'concurrency':c,'throughput_rps':round(n/dur,2),'avg_ms':round(statistics.mean(lat),2),'p95_ms':round(lat[int(.95*len(lat))-1],2),'errors':sum(not x[1] for x in out)})
