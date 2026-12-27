"""Evaluate JavaScript in the RoasTime page without restarting the app.

`kill -USR1 <RoasTime pid>` opens the main process's inspector on 9229; this asks
that process to run the expression in the window. python3 page.py '<expr>' | -f file
"""
import asyncio, json, sys, urllib.request, websockets

async def ev(expr):
    t = json.load(urllib.request.urlopen("http://127.0.0.1:9229/json/list", timeout=4))[0]
    code = ("(async()=>{const e=process.mainModule.require('electron');"
            "const w=e.BrowserWindow.getAllWindows()[0];"
            "try{return JSON.stringify({v:await w.webContents.executeJavaScript(%s,true)})}"
            "catch(x){return JSON.stringify({EXC:String(x&&x.stack||x)})}})()" % json.dumps(expr))
    async with websockets.connect(t["webSocketDebuggerUrl"], max_size=None) as ws:
        await ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate", "params": {
            "expression": code, "returnByValue": True, "awaitPromise": True, "includeCommandLineAPI": True}}))
        while True:
            d = json.loads(await ws.recv())
            if d.get("id") == 1:
                r = d.get("result", {})
                if "exceptionDetails" in r:
                    return {"EXC": r["exceptionDetails"].get("exception", {}).get("description")}
                v = json.loads(r["result"]["value"])
                return v.get("v", v)

if __name__ == "__main__":
    src = open(sys.argv[2]).read() if sys.argv[1] == "-f" else sys.argv[1]
    print(json.dumps(asyncio.run(ev(src)), indent=1)[:int(sys.argv[3]) if len(sys.argv) > 3 else 6000])
