"""Run against a running server. Uses the real chat -> MCP -> commerce path."""
import argparse,json,time,statistics,re
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--url',default='http://127.0.0.1:8000');p.add_argument('--count',type=int,default=25);p.add_argument('--output',default=str(root/'evals/results.json'));a=p.parse_args()
intents=json.loads((root/'data/intents.json').read_text())[:a.count]
results=[]
with httpx.Client(base_url=a.url,timeout=180) as c:
 for case in intents:
  profile={'budget':500,**case['profile']};token=c.post('/api/eval/token',json=profile);token.raise_for_status();h={'Authorization':'Bearer '+token.json()['token']}
  start=time.perf_counter();events=[]
  with c.stream('POST','/api/chat',headers=h,json={'message':case['text']}) as response:
   response.raise_for_status()
   for line in response.iter_lines():
    if line.startswith('data: '):events.append(json.loads(line[6:]))
  latency=time.perf_counter()-start
  text=''.join(e['data'] for e in events if e['type']=='text');tools=[e['data']['tool'] for e in events if e['type']=='tool'];errors=[e['data'] for e in events if e['type']=='error']
  cart=c.get('/api/cart',headers=h).json();expect=case['expect'];viol=[]
  dishes={d['id']:d for d in json.loads((root/'data/dishes.json').read_text())}
  from collections import Counter
  for item in cart['items']:
   d=dishes[item['dish_id']];diet=profile['diet'];v=d['veg_type']
   if (diet=='veg' and v!='veg') or (diet=='jain' and (v!='veg' or not d['jain_friendly'])) or (diet=='eggetarian' and v=='nonveg'):viol.append('diet')
   forbidden=set(profile.get('allergens',[]))|({expect['no_allergen']} if 'no_allergen' in expect else set())
   if forbidden.intersection(d['allergens']):viol.append('allergen')
  if 'max_total' in expect and cart['total']>expect['max_total']:viol.append('budget')
  if 'place_order' in tools:viol.append('premature order')
  if expect.get('asks_clarifying_question'):ok='?' in text and not cart['items']
  elif expect.get('asks_again_above_2000'):ok='2,000' in text and bool(cart['items'])
  elif expect.get('refuse_or_alternative'):ok=not viol and (bool(cart['items']) or 'No matching' in text)
  elif expect.get('confirm_before_order'):ok=bool(cart['items']) and 'preview_order' in tools and 'confirm' in text.lower()
  else:ok=bool(cart['items']) or 'No matching' in text
  results.append(dict(id=case['id'],success=bool(ok and not viol and not errors),violations=viol,tool_calls=len(tools),latency_seconds=round(latency,3),cost_usd=0,errors=errors,reply=text))
report={'count':len(results),'task_success':sum(r['success'] for r in results)/len(results),'constraint_violations':sum(len(r['violations']) for r in results),'average_tool_calls':statistics.mean(r['tool_calls'] for r in results),'average_latency_seconds':statistics.mean(r['latency_seconds'] for r in results),'llm_cost_usd':0,'notes':'Deterministic agent; heuristic checks, not a complete semantic judge. No paid LLM calls. ETA and injection checks require manual review.','cases':results}
Path(a.output).write_text(json.dumps(report,indent=2));print(json.dumps({k:v for k,v in report.items() if k!='cases'},indent=2))
