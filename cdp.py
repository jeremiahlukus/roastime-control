import asyncio, json, sys, urllib.request, websockets
async def ev(expr):
    t=[x for x in json.load(urllib.request.urlopen("http://127.0.0.1:9222/json",timeout=4)) if x.get("type")=="page"][0]
    async with websockets.connect(t["webSocketDebuggerUrl"], max_size=None) as ws:
        await ws.send(json.dumps({"id":1,"method":"Runtime.evaluate","params":{"expression":expr,"returnByValue":True,"awaitPromise":True}}))
        while True:
            d=json.loads(await ws.recv())
            if d.get("id")==1:
                r=d.get("result",{})
                if "exceptionDetails" in r: return {"EXC": r["exceptionDetails"].get("exception",{}).get("description") or r["exceptionDetails"].get("text")}
                return r.get("result",{}).get("value")
if __name__=="__main__":
    src=open(sys.argv[2]).read() if sys.argv[1]=="-f" else sys.argv[1]
    print(json.dumps(asyncio.run(ev(src)),indent=1)[:6000])
