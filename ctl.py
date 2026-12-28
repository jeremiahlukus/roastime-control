#!/usr/bin/env python3
"""Roast controller. Polls RoasTime, applies a profile, logs, and exits (code 0) at moments the operator should hear about.

  ctl.py <profile>     start a roast with profiles/<profile>.json (delete ctl_state.json first)
  ctl.py               continue the roast in ctl_state.json
  ctl.py --check       read every profile and say what is wrong with it
"""
import glob, json, os, sys, time
D=os.path.dirname(os.path.abspath(__file__)); SF=os.path.join(D,"ctl_state.json"); LOG=os.path.join(D,"roast.log")

def load(name):
    p=json.load(open(os.path.join(D,"profiles",name+".json")))
    bad=problems(p)
    if bad: sys.exit(f"profiles/{name}.json: "+"; ".join(bad))
    return p
def problems(p):
    bad=[]
    for k in ("name","green_g","preheat","charge","steps","drop","too_hot"):
        if k not in p: bad.append(f"missing {k}")
    if bad: return bad
    temps=[s["ibts"] for s in p["steps"]]
    if temps!=sorted(temps): bad.append("steps are not in rising order of temperature")
    if sum(1 for s in p["steps"] if s.get("at_first_crack"))!=1: bad.append("exactly one step must have at_first_crack")
    for s in p["steps"]+[{"set":p["charge"]}]:
        for k,v in s["set"].items():
            if k not in ("power","fan","drum") or not 1<=v<=9: bad.append(f"bad setting {k}={v}")
    d=p["drop"]
    if not d["min"]<=d["if_no_mark"]<=d["max"]<p["too_hot"]: bad.append("drop temperatures out of order")
    if d["no_mark_by"]>=d["min"]: bad.append("no_mark_by must be under the lowest drop temperature")
    return bad

if __name__=="__main__":
    if sys.argv[1:]==["--check"]:
        ok=True
        for f in sorted(glob.glob(os.path.join(D,"profiles","*.json"))):
            bad=problems(json.load(open(f))); ok=ok and not bad
            print(os.path.basename(f), "ok" if not bad else "; ".join(bad))
        sys.exit(0 if ok else 1)
    from r import state, run, R, CMD
    S=json.load(open(SF)) if os.path.exists(SF) else {"done":[], "last_bump":0, "fc_ibts":None, "target":None, "told":[]}
    if len(sys.argv)>1:
        if S.get("profile") not in (None,sys.argv[1]): sys.exit(f"ctl_state.json is a roast of {S['profile']}: delete it before a new roast")
        S["profile"]=sys.argv[1]
    if not S.get("profile"): sys.exit("which profile? ctl.py <profile>: "+", ".join(sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(D,"profiles","*.json")))))
    P=load(S["profile"]); C=P["charge"]; DROP=P["drop"]
    FC=next(s for s in P["steps"] if s.get("at_first_crack"))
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
    save()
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
        if ph and ph!=P["preheat"] and "preheat" not in S["told"] and st=="Preheat":
            S["told"].append("preheat"); log(f"preheat target on the roaster is {ph}; the profile says {P['preheat']}")
        if "charge" not in S["told"] and (st=="Charge" or (st=="Preheat" and ph and ib>=ph-2)):
            S["told"].append("charge"); stop(f"Preheat reached: IBTS {ib:.0f} on a target of {ph} (status {st}). Ready to charge {P['green_g']} g.")
        if st=="Roasting":
            if "init" not in S["done"]:
                time.sleep(2); ok=[setv(k,C[k]) for k in ("power","fan","drum")]
                run(f"(()=>{{const a={R}.activeRoast; a.roastName={json.dumps(P['name'])}; a.weightGreen={int(P['green_g'])}; return 1}})()")
                S["done"].append("init"); save()
                stop(f"Roast started. Named and set to {P['green_g']} g. Initial settings P{C['power']} F{C['fan']} D{C['drum']} sent, confirmed={ok}.")
            if t>=240:
                # latest acceptable time (s) to reach each IBTS mark; behind it -> one more power step (max P9)
                for T,lim in P.get("pace",[]):
                    if ib<T and t>lim and f"pace{T}" not in S["done"] and (ls.get("power") or C["power"])<9 and FC["name"] not in S["done"]:
                        np=(ls.get("power") or C["power"])+1; setv("power",np); S["done"].append(f"pace{T}"); save()
                        log(f"behind pace (IBTS {ib:.0f} < {T} at {mmss(t)}): power raised to P{np}")
                for step in P["steps"]:
                    if step["name"] not in S["done"] and ib>=step["ibts"]:
                        for k,v in step["set"].items():
                            setv(k,v)
                        S["done"].append(step["name"]); save(); log(f"step {step['name']} at t={mmss(t)} IBTS={ib:.1f}")
                        if step.get("notify"): stop(f"IBTS {ib:.0f} at {mmss(t)}: {step['notify']}")
                if s.get("fc") and S["fc_ibts"] is None:
                    S["fc_ibts"]=ib; S["target"]=max(DROP["min"],min(DROP["max"],round(ib+DROP["after_first_crack"]))); save()
                    if FC["name"] not in S["done"]:
                        for k,v in FC["set"].items():
                            setv(k,v)
                        S["done"].append(FC["name"]); save()
                    log(f"first crack marked at t={mmss(t)} IBTS={ib:.1f}; drop target {S['target']}")
                if S["target"] is None and ib>=DROP["no_mark_by"]:
                    S["target"]=DROP["if_no_mark"]; save(); log(f"no first crack mark by {DROP['no_mark_by']}; drop target defaults to {S['target']}")
                if S["target"] and ib>=S["target"] and "ended" not in S["told"]:
                    run(f"{R}.sendCommandToRoaster(1).then(x=>1)"); S["told"].append("ended"); S["told"].append("drop")
                    stop(f"IBTS {ib:.1f} at {mmss(t)}: reached drop target {S['target']}. PRS pressed to end the roast and start cooling.")
                if S["target"] and ib>=S["target"]-3 and "drop" not in S["told"]:
                    S["told"].append("drop"); stop(f"IBTS {ib:.1f} at {mmss(t)}: within 3 of drop target {S['target']}.")
                if ib>=P["too_hot"] and "hot" not in S["told"]:
                    S["told"].append("hot"); stop(f"IBTS {ib:.1f}: past {P['too_hot']}, hotter than this roast should go. Drop now.")
        if st in("Cooling","Cooldown") and "init" in S["done"]:
            stop(f"Roaster is in {st}. Roast time {mmss(t)}, last IBTS {ib:.1f}.")
        if st in("Disconnected","Issue"):
            if "disc" not in S["told"]: S["told"].append("disc"); stop(f"Roaster status is {st}.")
        time.sleep(2)
