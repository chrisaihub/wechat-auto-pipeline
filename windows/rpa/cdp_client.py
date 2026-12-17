import json, urllib.request, time
import websocket


def tabs():
    return json.loads(urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=8).read().decode())


def find_devplat():
    for x in tabs():
        if x.get("type") == "page" and "developers.weixin.qq.com" in (x.get("url") or ""):
            return x
    return None


def find_url(sub):
    for x in tabs():
        if x.get("type") == "page" and sub in (x.get("url") or ""):
            return x
    return None


class CDP:
    def __init__(self, wsurl):
        self.ws = websocket.create_connection(wsurl, timeout=60, suppress_origin=True)
        self.mid = 0

    def call(self, method, params=None):
        self.mid += 1
        mid = self.mid
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                return msg

    def js(self, expr, awaitp=False):
        r = self.call("Runtime.evaluate", {"expression": expr, "returnByValue": True,
                                           "awaitPromise": awaitp, "userGesture": True})
        res = r.get("result", {})
        if "exceptionDetails" in res:
            return {"__err": str(res["exceptionDetails"])[:800]}
        return res.get("result", {}).get("value")

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def with_page(tab, fn):
    c = CDP(tab["webSocketDebuggerUrl"])
    try:
        return fn(c)
    finally:
        c.close()