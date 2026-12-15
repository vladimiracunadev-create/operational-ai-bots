"""Cliente local del webhook. Requiere que serve esté ejecutándose con el mismo token."""
import json, os, urllib.request, uuid
body={'type':'order.created','id':uuid.uuid4().hex,'payload':{'order_id':'WEB-DEMO','status':'confirmed','amount':2500}}
req=urllib.request.Request('http://127.0.0.1:8765/api/events',data=json.dumps(body).encode(),headers={'Authorization':'Bearer '+os.environ['UBF_WEBHOOK_TOKEN'],'Content-Type':'application/json'},method='POST')
with urllib.request.urlopen(req,timeout=10) as response:
    print(response.status,response.read().decode())
