#!/usr/bin/env python3
"""Roast controller. Polls RoasTime, applies the plan, logs, and exits (code 0) at moments the operator should hear about."""
import json, os, sys, time
from r import state, run, R, CMD
D=os.path.dirname(os.path.abspath(__file__)); SF=os.path.join(D,"ctl_state.json"); LOG=os.path.join(D,"roast.log")
S=json.load(open(SF)) if os.path.exists(SF) else {"done":[], "last_bump":0, "fc_ibts":None, "target":None, "told":[]}
def save(): json.dump(S,open(SF,"w"))
def log(m):
    line=time.strftime("%H:%M:%S ")+m; print(line, flush=True); open(LOG,"a").write(line+"\n")
def mmss(t): return f"{int(t)//60}:{int(t)%60:02d}"
def setv(kind,val):
    for attempt in range(3):
        run(f"{R}.sendCommandToRoaster({CMD[kind]},{int(val)}).then(x=>1)")
        for _ in range(4):
            time.sleep(1.5); s=state()
            if (s.get("last") or {}).get(kind)==val: log(f"SET {kind}={val} confirmed"); return True
    log(f"FAILED to confirm {kind}={val}; roaster reports {s.get('last')}"); return False
def stop(msg): log("NOTIFY "+msg); save(); sys.exit(0)
NAME="Claude - Polar Expresso Holiday Blend"
# latest acceptable time (s) to reach each IBTS mark; behind it -> one more power step (max P9)
PACE=[(150,270),(170,390),(190,540)]
STEPS=[("yellow150",150,[("fan",3)]),("mid175",175,[("fan",4)]),("pre190",190,[("power",7)]),("fc199",199,[("power",6),("fan",5)]),("dev208",208,[("power",5),("fan",6)])]
lastlog=0
while True:
    try: s=state()
    except Exception as e: log(f"read error {e}"); time.sleep(2); continue
    st=s["status"]; t=s.get("t") or 0; ib=s.get("ibts") or 0; pr=s.get("probe") or 0; ls=s.get("last") or {}
    if time.time()-lastlog>=15:
        log(f"{st} t={mmss(t)} IBTS={ib:.1f} probe={pr:.1f} RoR={s.get('ror')} P{ls.get('power')} F{ls.get('fan')} D{ls.get('drum')}"); lastlog=time.time()
    # RoasTime can keep showing "Preheat" after the roaster has reached its target and stopped heating,
    # so the temperature itself also counts as ready to charge.
    ph=s.get("preheat") or 0
    if "charge" not in S["told"] and (st=="Charge" or (st=="Preheat" and ph and ib>=ph-2)):
        S["told"].append("charge"); stop(f"Preheat reached: IBTS {ib:.0f} on a target of {ph} (status {st}). Ready to charge.")
    if st=="Roasting":
        if "init" not in S["done"]:
            time.sleep(2); ok=[setv("power",8), setv("fan",2), setv("drum",9)]
            run(f"(()=>{{const a={R}.activeRoast; a.roastName={json.dumps(NAME)}; a.weightGreen=800; return 1}})()")
            S["done"].append("init"); save()
            stop(f"Roast started. Named and set to 800 g. Initial settings P8 F2 D9 sent, confirmed={ok}.")
        if t>=240:
            for T,lim in PACE:
                if ib<T and t>lim and f"pace{T}" not in S["done"] and (ls.get("power") or 8)<9 and "fc199" not in S["done"]:
                    np=(ls.get("power") or 8)+1; setv("power",np); S["done"].append(f"pace{T}"); save()
                    log(f"behind pace (IBTS {ib:.0f} < {T} at {mmss(t)}): power raised to P{np}")
            for name,temp,acts in STEPS:
                if name not in S["done"] and ib>=temp:
                    for k,v in acts:
                        setv(k,v)
                    S["done"].append(name); save(); log(f"step {name} at t={mmss(t)} IBTS={ib:.1f}")
                    if name=="pre190": stop(f"IBTS {ib:.0f} at {mmss(t)}: P7, first crack expected soon.")
            if s.get("fc") and S["fc_ibts"] is None:
                S["fc_ibts"]=ib; S["target"]=max(213,min(219,round(ib+17))); save()
                if "fc199" not in S["done"]: setv("power",6); setv("fan",5); S["done"].append("fc199"); save()
                log(f"first crack marked at t={mmss(t)} IBTS={ib:.1f}; drop target {S['target']}")
            if S["target"] is None and ib>=206: S["target"]=216; save(); log("no first crack mark by 206; drop target defaults to 216")
            if S["target"] and ib>=S["target"] and "ended" not in S["told"]:
                run(f"{R}.sendCommandToRoaster(1).then(x=>1)"); S["told"].append("ended"); S["told"].append("drop")
                stop(f"IBTS {ib:.1f} at {mmss(t)}: reached drop target {S['target']}. PRS pressed to end the roast and start cooling.")
            if S["target"] and ib>=S["target"]-3 and "drop" not in S["told"]:
                S["told"].append("drop"); stop(f"IBTS {ib:.1f} at {mmss(t)}: within 3 of drop target {S['target']}.")
            if ib>=221 and "hot" not in S["told"]:
                S["told"].append("hot"); stop(f"IBTS {ib:.1f}: past 221, second crack territory. Drop now.")
    if st in("Cooling","Cooldown") and "init" in S["done"]:
        stop(f"Roaster is in {st}. Roast time {mmss(t)}, last IBTS {ib:.1f}.")
    if st in("Disconnected","Issue"): 
        if "disc" not in S["told"]: S["told"].append("disc"); stop(f"Roaster status is {st}.")
    time.sleep(2)
