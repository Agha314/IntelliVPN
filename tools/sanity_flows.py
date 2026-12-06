import sys
import pandas as pd

csv, port, ref_csv, label = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
df = pd.read_csv(csv)
ref = pd.read_csv(ref_csv, nrows=5)
ok = True

print("flows:", len(df))

missing = set(ref.columns) - set(df.columns) - {"label"}
extra = set(df.columns) - set(ref.columns)
print("columns reference se kam:", sorted(missing))
print("columns reference se zyada:", sorted(extra))
if missing or extra or "label" not in ref.columns:
    print("FAIL: columns reference se match nahi karte")
    ok = False

print("protocol values:", df["protocol"].value_counts().to_dict())
if not (df["protocol"] == 17).all():
    print("FAIL: sab flows UDP (17) nahi hain")
    ok = False

on_port = ((df["src_port"] == port) | (df["dst_port"] == port)).sum()
print("flows jin me port", port, "hai:", on_port, "/", len(df))
if on_port != len(df):
    print("FAIL: kuch flows galat port par hain")
    ok = False

d = df["flow_duration"]
print("duration (s): median", round(d.median(), 2), "mean", round(d.mean(), 2), "max", round(d.max(), 2))
print("30 s se lambe flows:", (d > 30).sum())
if (d > 30).any():
    print("FAIL: 30 s se lamba flow hai")
    ok = False

if ok:
    out = csv.replace(".csv", "_labeled.csv")
    df["label"] = label
    df = df[list(ref.columns)]
    df.to_csv(out, index=False)
    print("OK: saved", out)
else:
    print("labeled CSV nahi banayi")
