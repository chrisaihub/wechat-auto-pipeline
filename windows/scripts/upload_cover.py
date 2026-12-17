import json, urllib.request, os, uuid
import numpy as np
import cv2

TEMP = r"C:\Users\Chris\AppData\Roaming\Tencent\Marvis\User\oAN1i2Way-uXeAZZVShmwcshguJw\workspace\conv_528a24e65caf40899b6b913937d0fed8\temp"
tk = json.load(open(os.path.join(TEMP, "access_token.json")))["access_token"]

# 生成封面图 900x383
img = np.full((383, 900, 3), 245, dtype=np.uint8)
cv2.rectangle(img, (0, 0), (900, 383), (60, 60, 60), 3)
cv2.putText(img, "TEST DRAFT", (60, 150), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (40, 40, 40), 4)
cv2.putText(img, "do not publish  2026-12-17", (60, 230), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (90, 90, 90), 2)
cover = os.path.join(TEMP, "test_cover.jpg")
cv2.imwrite(cover, img)
print("cover:", cover, os.path.getsize(cover))

boundary = "----wx" + uuid.uuid4().hex
data = open(cover, "rb").read()
parts = []
parts.append(("--" + boundary + "\r\n").encode())
parts.append(b'Content-Disposition: form-data; name="media"; filename="test_cover.jpg"\r\n')
parts.append(b"Content-Type: image/jpeg\r\n\r\n")
parts.append(data)
parts.append(("\r\n--" + boundary + "--\r\n").encode())
body = b"".join(parts)

url = "https://api.weixin.qq.com/cgi-bin/material/add_material?access_token=" + tk + "&type=image"
req = urllib.request.Request(url, data=body, headers={"Content-Type": "multipart/form-data; boundary=" + boundary})
try:
    r = urllib.request.urlopen(req, timeout=40).read().decode()
except Exception as e:
    r = "EXC " + str(e)
print("material/add_material:", r[:500])
open(os.path.join(TEMP, "material_result.json"), "w", encoding="utf-8").write(r)