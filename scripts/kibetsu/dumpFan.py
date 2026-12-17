# 一時：fan ファイルの並びを調べるため、指定した登番の行をバイト位置つきでログに出す（main に入れない）
import sys
path = sys.argv[1]
tobans = sys.argv[2:]
b = open(path, "rb").read()
lines = [l for l in b.split(b"\r\n") if l]
print("行数", len(lines), "長さ", sorted(set(len(l) for l in lines))[:10])
for l in lines:
    if l[:4].decode("ascii", "replace") in tobans:
        print("=" * 20, l[:4].decode())
        for i in range(0, len(l), 40):
            print("%4d %s" % (i, l[i:i + 40].decode("cp932", "replace")))
