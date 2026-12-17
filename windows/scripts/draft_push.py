# -*- coding: utf-8 -*-
import json, os, re, urllib.request, sys

TEMP = r"C:\Users\Chris\AppData\Roaming\Tencent\Marvis\User\oAN1i2Way-uXeAZZVShmwcshguJw\workspace\conv_528a24e65caf40899b6b913937d0fed8\temp"
OUTPUT = r"C:\Users\Chris\AppData\Roaming\Tencent\Marvis\User\oAN1i2Way-uXeAZZVShmwcshguJw\workspace\conv_528a24e65caf40899b6b913937d0fed8\output"

tk = json.load(open(os.path.join(TEMP, "access_token.json"), encoding="utf-8"))["access_token"]

P_STYLE = 'margin:0 0 20px;line-height:1.9;font-size:16px;color:#3f3f3f;letter-spacing:0.4px;'
H2_STYLE = 'margin:36px 0 18px;line-height:1.6;font-size:19px;font-weight:bold;color:#111;border-left:4px solid #111;padding-left:10px;'
LI_STYLE = 'margin:0 0 14px;line-height:1.85;font-size:16px;color:#3f3f3f;letter-spacing:0.4px;'
QUOTE_STYLE = 'margin:28px 0;padding:16px 18px;background:#f5f5f3;line-height:1.85;font-size:15px;color:#555;border-left:3px solid #999;'


def inline(s):
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    return s


def md_to_html(md):
    lines = [l.rstrip() for l in md.split("\n")]
    out = []
    buf_list = []

    def flush_list():
        if buf_list:
            items = "".join(f'<li style="{LI_STYLE}">{inline(x)}</li>' for x in buf_list)
            out.append(f'<ul style="margin:0 0 20px;padding-left:22px;">{items}</ul>')
            buf_list.clear()

    for ln in lines:
        s = ln.strip()
        if not s:
            flush_list()
            continue
        if s == "---":
            flush_list()
            out.append('<p style="margin:30px 0;text-align:center;color:#ccc;font-size:14px;">· · ·</p>')
        elif s.startswith("# "):
            continue  # 标题不进正文
        elif s.startswith("## "):
            flush_list()
            out.append(f'<h2 style="{H2_STYLE}">{inline(s[3:])}</h2>')
        elif s.startswith("- "):
            buf_list.append(s[2:])
        elif s.startswith("*") and s.endswith("*") and len(s) > 2:
            flush_list()
            out.append(f'<p style="margin:0;line-height:1.8;font-size:13px;color:#999;">{inline(s.strip("*"))}</p>')
        else:
            flush_list()
            out.append(f'<p style="{P_STYLE}">{inline(s)}</p>')
    flush_list()
    return '<section style="padding:8px 0;">' + "".join(out) + "</section>"


def post_json(url, payload):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read().decode("utf-8"))


def upload_cover(path):
    boundary = "----WXBoundary7d91f3a2c5"
    with open(path, "rb") as f:
        raw = f.read()
    fn = os.path.basename(path)
    body = b""
    body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"media\"; filename=\"{fn}\"\r\nContent-Type: image/jpeg\r\n\r\n".encode()
    body += raw + b"\r\n"
    body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"description\"\r\n\r\n".encode()
    body += json.dumps({"title": fn}).encode() + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    url = "https://api.weixin.qq.com/cgi-bin/material/add_material?access_token=%s&type=image" % tk
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "multipart/form-data; boundary=%s" % boundary})
    return json.loads(urllib.request.urlopen(req, timeout=90).read().decode("utf-8"))


ARTICLES = [
    {
        "md": os.path.join(OUTPUT, "文章01_中间那一层正在消失.md"),
        "cover": os.path.join(TEMP, "cover1.jpg"),
        "author": "野径自修",
        "digest": "光辉国际调查里 41% 的员工说，公司已经大幅削减管理层级。被抽走的不是岗位，是你往上走的那级台阶。",
    },
    {
        "md": os.path.join(OUTPUT, "文章02_同一款AI差距17倍.md"),
        "cover": os.path.join(TEMP, "cover2.jpg"),
        "author": "野径自修",
        "digest": "88% 的职场人已经在用 AI，真正用透的只有 5%。差距不在工具，在你提问的结构。",
    },
    {
        "md": os.path.join(OUTPUT, "文章03_你装了太多工具但能力没变.md"),
        "cover": os.path.join(TEMP, "cover3.jpg"),
        "author": "野径自修",
        "digest": "平均软件许可利用率只有 49%。你装了二十个工具，真正干活的可能只有两个。",
    },
]

results = []
for a in ARTICLES:
    md = open(a["md"], encoding="utf-8").read()
    title = md.split("\n")[0].lstrip("# ").strip()
    html = md_to_html(md)
    up = upload_cover(a["cover"])
    if "media_id" not in up:
        print("COVER FAIL", a["cover"], up)
        results.append((title, "cover_fail", up))
        continue
    thumb = up["media_id"]
    payload = {"articles": [{
        "title": title,
        "author": a["author"],
        "digest": a["digest"],
        "content": html,
        "content_source_url": "",
        "thumb_media_id": thumb,
        "need_open_comment": 0,
        "only_fans_can_comment": 0,
    }]}
    r = post_json("https://api.weixin.qq.com/cgi-bin/draft/add?access_token=" + tk, payload)
    results.append((title, r.get("media_id") or r, None))
    print("draft/add ->", title, "|", r)

cnt = json.loads(urllib.request.urlopen("https://api.weixin.qq.com/cgi-bin/draft/count?access_token=" + tk, timeout=20).read().decode("utf-8"))
print("draft/count:", cnt)
json.dump(results, open(os.path.join(TEMP, "publish3_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)