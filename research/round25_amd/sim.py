"""AMD马 规则复查用的独立回测 (逻辑逐条对照 breakout_race.py: amd_scan / fill_pending / amd_bar)。"""
import csv, gzip, sys, json
from bisect import bisect_left
from datetime import datetime, timezone

H, H4 = 3600, 14400
N, K, M, HOLD_H, M2, M3, BE, BUF = 12, 3.0, 3, 192, 2.0, 4.0, 0.2, 0.0003
RISK, CAP, SLIP, FUND8 = 40.0, 25000.0, 0.0004, 0.0001
T = lambda s: int(datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
FWD, MID = T("2026-11-13"), T("2025-02-01")


def load(path):
    ts, o, h, l, c = [], [], [], [], []
    with gzip.open(path, "rt") as f:
        for r in csv.reader(f):
            if not r or not r[0].isdigit():
                continue
            t = int(r[0]); t = t // 1000 if t > 10 ** 11 else t
            ts.append(t); o.append(float(r[1])); h.append(float(r[2])); l.append(float(r[3])); c.append(float(r[4]))
    return ts, o, h, l, c


def bars4(d):
    ts, o, h, l, c = d
    B = []
    for i in range(len(ts)):
        k = ts[i] // H4 * H4
        if B and B[-1][0] == k:
            b = B[-1]; b[2] = max(b[2], h[i]); b[3] = min(b[3], l[i]); b[4] = c[i]; b[5] += 1
        else:
            B.append([k, o[i], h[i], l[i], c[i], 1])
    return B


def signals(B, box_cap=None, n=N, k=K):
    out, setup, next_ts = [], None, 0
    for i in range(n + 15, len(B)):
        cur = B[i]; t4 = cur[0]
        if cur[5] < 48:
            continue
        if setup is None and t4 >= next_ts:
            trs = []
            for q in range(i - n - 14, i - n):
                x, p = B[q], B[q - 1]
                trs.append(max(x[2] - x[3], abs(x[2] - p[4]), abs(x[3] - p[4])))
            atr = sum(trs) / 14
            box = B[i - n:i]
            bh, bl = max(x[2] for x in box), min(x[3] for x in box)
            if bh - bl <= k * atr and (box_cap is None or (bh - bl) / bl <= box_cap):
                dn = cur[3] < bl and cur[2] <= bh
                up = cur[2] > bh and cur[3] >= bl
                if dn or up:
                    setup = {"side": 1 if dn else -1, "lo": bl, "hi": bh, "ext": cur[3] if dn else cur[2], "i_ts": t4}
        if setup is None:
            continue
        d = setup["side"]
        setup["ext"] = min(setup["ext"], cur[3]) if d == 1 else max(setup["ext"], cur[2])
        ok = cur[4] > setup["lo"] if d == 1 else cur[4] < setup["hi"]
        if ok:
            ext, stt = setup["ext"], (setup["hi"] if d == 1 else setup["lo"])
            out.append({"side": d, "sl": ext * (1 - d * BUF), "from_ts": t4 + H4, "st": stt, "D": (stt - ext) * d,
                        "boxpct": (setup["hi"] - setup["lo"]) / setup["lo"]})
            setup = None; next_ts = t4 + H4
        elif t4 >= setup["i_ts"] + M * H4:
            setup = None; next_ts = t4 + H4
    return out


def targets(px, d, dist, p, mode, rc):
    t2, t3 = p["st"] + d * M2 * p["D"], p["st"] + d * M3 * p["D"]
    if mode == "near":
        t2, t3 = p["st"], p["st"] + d * p["D"]
    if rc:
        c2, c3 = px + d * rc[0] * dist, px + d * rc[1] * dist
        t2 = min(t2, c2) if d == 1 else max(t2, c2)
        t3 = min(t3, c3) if d == 1 else max(t3, c3)
    return [px + d * dist, t2, t3]


def trades(d5, sigs, mode="base", rc=None):
    ts, o, h, l, c = d5
    out, free_after = [], -1
    for p in sigs:
        i = bisect_left(ts, p["from_ts"])
        if i >= len(ts) or ts[i] >= p["from_ts"] + H or ts[i] <= free_after:
            continue
        px, d, sl = o[i], p["side"], p["sl"]
        dist = (px - sl) * d
        if dist <= 0:
            continue
        tg = targets(px, d, dist, p, mode, rc)
        if (tg[1] - px) * d < 0.3 * dist:
            continue
        n = round(min(RISK / (dist / px), CAP), 0)
        s1, left, hit, g, hold, e_ts, x_ts = px - d * BE * dist, [True] * 3, 0, 0.0, 0.0, ts[i], ts[i] + HOLD_H * H
        j, fresh = i, True
        while j < len(ts):
            t = ts[j]
            hs = l[j] <= sl if d == 1 else h[j] >= sl
            if hs:
                x = sl
                if not fresh and ((d == 1 and o[j] < x) or (d == -1 and o[j] > x)):
                    x = o[j]
                for q in range(3):
                    if left[q]:
                        g += (x - px) * d / 3; hold += (t - e_ts) / 3; left[q] = False
            else:
                new = 0
                for q in range(3):
                    if left[q] and (h[j] >= tg[q] if d == 1 else l[j] <= tg[q]):
                        g += (tg[q] - px) * d / 3; hold += (t - e_ts) / 3; left[q] = False; new += 1
                if new:
                    hit += new
                    if (s1 - sl) * d > 0:
                        sl = s1
                if any(left) and t >= x_ts:
                    for q in range(3):
                        if left[q]:
                            g += (c[j] - px) * d / 3; hold += (t - e_ts) / 3; left[q] = False
            if not any(left):
                break
            j += 1; fresh = False
        if any(left):
            continue   # 数据结束还没走完的单不计
        free_after = ts[j]
        net = n * g / px - (n * SLIP + n * FUND8 * hold / 28800)
        out.append({"ts": e_ts, "xts": ts[j], "d": d, "e": px, "net": net, "hit": hit, "sl_pct": dist / px,
                    "r2": (tg[1] - px) * d / dist, "r3": (tg[2] - px) * d / dist, "boxpct": p["boxpct"]})
    return out


def stats(tr):
    if not tr:
        return dict(n=0, net=0, win=0, dd=0, h2=0)
    tr = sorted(tr, key=lambda x: x["xts"])
    eq = pk = dd = 0.0
    for t in tr:
        eq += t["net"]; pk = max(pk, eq); dd = max(dd, pk - eq)
    return dict(n=len(tr), net=round(eq), win=round(100 * sum(t["net"] > 0 for t in tr) / len(tr)), dd=round(dd),
                h2=round(100 * sum(t["hit"] >= 2 for t in tr) / len(tr), 1))
