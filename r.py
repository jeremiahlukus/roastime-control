#!/usr/bin/env python3
"""Roaster helper: r.py state | preheat C | prs | power N | fan N | drum N | yellow | fc"""
import asyncio, json, sys
from cdp import ev
R="document.querySelector('#app').__vue_app__.config.globalProperties.$pinia._s.get('roaster')"
STATE="""(() => { const r=%s; const a=r.activeRoast||{}; const L=x=>Array.isArray(x)&&x.length?x[x.length-1]:null; const d=r.roasterData||{};
 return JSON.stringify({status:r.status, t:a.totalRoastTime, n:(a.beanTemperature||[]).length, probe:L(a.beanTemperature), ibts:L(a.drumTemperature), ror:L(a.ibtsDerivative), probeRor:L(a.beanDerivative),
  preheat:a.preheatTemperature, power:d.power??d.powerSetting, fan:d.fan??d.fanSetting, drum:d.drum??d.drumSetting, last:(r.activeRoastMeta||{}).lastSettings, yel:a.indexYellowingStart, fc:a.indexFirstCrackStart, start:a.roastStartIndex, name:a.roastName, weight:a.weightGreen}); })()""" % R
def run(js): return asyncio.run(ev(js))
def state(): return json.loads(run(STATE))  # stringify in the page: reactive objects come back empty otherwise
CMD={"preheat":9,"power":3,"fan":12,"drum":0}
if __name__=="__main__":
    c=sys.argv[1]
    if c=="state": print(json.dumps(state()))
    elif c in CMD: print(run(f"{R}.sendCommandToRoaster({CMD[c]},{int(sys.argv[2])}).then(x=>JSON.stringify(x||null))")); 
    elif c=="prs": print(run(f"{R}.sendCommandToRoaster(1).then(x=>JSON.stringify(x||null))"))
    elif c=="yellow": print(run(f"(()=>{{{R}.yellowing(); return 'marked'}})()"))
    elif c=="fc": print(run(f"(()=>{{{R}.crack(2); return 'marked'}})()"))
