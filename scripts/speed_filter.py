import requests, re, os
from concurrent.futures import ThreadPoolExecutor, as_completed

TIMEOUT = 5
MAX_WORKERS = 20
PRIOR_DOMAIN = "http://go.kdsvip.top/"

def test_task(item):
    row, url = item
    try:
        r = requests.get(url, timeout=TIMEOUT, stream=True)
        if r.status_code < 400:
            return (row, True)
    except Exception:
        pass
    return (row, False)

def batch_filter(rows):
    tasks = [(r, r.split(",",1)[1]) for r in rows]
    results_map = {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [executor.submit(test_task, t) for t in tasks]
        for fut in as_completed(futures):
            row, ok = fut.result()
            results_map[row] = ok
    valid_rows = [r for r in rows if results_map.get(r, False)]
    return valid_rows

def cctv_sort_key(name):
    m = re.match(r"CCTV(\d+)(\+?)", name)
    if m:
        num = int(m.group(1))
        plus = 1 if m.group(2) == "+" else 0
        return (num, plus)
    return (9999, 0)

def reorder_cctv(valid_list):
    """
    央视频道重排：
    1. go.kdsvip.top域名的源放前面，内部按CCTV数字排序
    2. 其余源放后面，同样按CCTV数字排序
    """
    priority = []
    normal = []
    for line in valid_list:
        _, url = line.split(",",1)
        if url.startswith(PRIOR_DOMAIN):
            priority.append(line)
        else:
            normal.append(line)
    # 两组分别执行CCTV排序
    priority.sort(key=lambda x: cctv_sort_key(x.split(",")[0]))
    normal.sort(key=lambda x: cctv_sort_key(x.split(",")[0]))
    return priority + normal

lines_all = open("tmp_all.txt","r",encoding="utf-8").read().splitlines()
out = []
in_cctv = False
in_weishi = False
buf_cctv = []
buf_weishi = []

for ln in lines_all:
    ln_strip = ln.strip()
    if ln_strip == "":
        out.append(ln)
        continue
    if ln.endswith(",#genre#"):
        if in_cctv:
            valid = batch_filter(buf_cctv)
            final = reorder_cctv(valid)
            out.extend(final)
            buf_cctv = []
            in_cctv = False
        if in_weishi:
            valid = batch_filter(buf_weishi)
            out.extend(valid)
            buf_weishi = []
            in_weishi = False
        if ln == "央视频道,#genre#":
            in_cctv = True
        elif ln == "卫视频道,#genre#":
            in_weishi = True
        out.append(ln)
        continue
    if in_cctv:
        buf_cctv.append(ln)
        continue
    if in_weishi:
        buf_weishi.append(ln)
        continue
    out.append(ln)

# 文件末尾兜底处理
if in_cctv and buf_cctv:
    valid = batch_filter(buf_cctv)
    final = reorder_cctv(valid)
    out.extend(final)
if in_weishi and buf_weishi:
    valid = batch_filter(buf_weishi)
    out.extend(valid)

with open("ZB.TXT","w",encoding="utf-8") as f:
    f.write("\n".join(out)+"\n")
os.remove("tmp_all.txt")
import requests, re, os
from concurrent.futures import ThreadPoolExecutor, as_completed

TIMEOUT = 5
MAX_WORKERS = 20
PRIOR_DOMAIN = "http://go.kdsvip.top/"

def test_task(item):
    row, url = item
    try:
        r = requests.get(url, timeout=TIMEOUT, stream=True)
        if r.status_code < 400:
            return (row, True)
    except Exception:
        pass
    return (row, False)

def batch_filter(rows):
    tasks = [(r, r.split(",",1)[1]) for r in rows]
    results_map = {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [executor.submit(test_task, t) for t in tasks]
        for fut in as_completed(futures):
            row, ok = fut.result()
            results_map[row] = ok
    valid_rows = [r for r in rows if results_map.get(r, False)]
    return valid_rows

def cctv_sort_key(name):
    m = re.match(r"CCTV(\d+)(\+?)", name)
    if m:
        num = int(m.group(1))
        plus = 1 if m.group(2) == "+" else 0
        return (num, plus)
    return (9999, 0)

def reorder_cctv(valid_list):
    """
    央视频道重排：
    1. go.kdsvip.top域名的源放前面，内部按CCTV数字排序
    2. 其余源放后面，同样按CCTV数字排序
    """
    priority = []
    normal = []
    for line in valid_list:
        _, url = line.split(",",1)
        if url.startswith(PRIOR_DOMAIN):
            priority.append(line)
        else:
            normal.append(line)
    # 两组分别执行CCTV排序
    priority.sort(key=lambda x: cctv_sort_key(x.split(",")[0]))
    normal.sort(key=lambda x: cctv_sort_key(x.split(",")[0]))
    return priority + normal

lines_all = open("tmp_all.txt","r",encoding="utf-8").read().splitlines()
out = []
in_cctv = False
in_weishi = False
buf_cctv = []
buf_weishi = []

for ln in lines_all:
    ln_strip = ln.strip()
    if ln_strip == "":
        out.append(ln)
        continue
    if ln.endswith(",#genre#"):
        if in_cctv:
            valid = batch_filter(buf_cctv)
            final = reorder_cctv(valid)
            out.extend(final)
            buf_cctv = []
            in_cctv = False
        if in_weishi:
            valid = batch_filter(buf_weishi)
            out.extend(valid)
            buf_weishi = []
            in_weishi = False
        if ln == "央视频道,#genre#":
            in_cctv = True
        elif ln == "卫视频道,#genre#":
            in_weishi = True
        out.append(ln)
        continue
    if in_cctv:
        buf_cctv.append(ln)
        continue
    if in_weishi:
        buf_weishi.append(ln)
        continue
    out.append(ln)

# 文件末尾兜底处理
if in_cctv and buf_cctv:
    valid = batch_filter(buf_cctv)
    final = reorder_cctv(valid)
    out.extend(final)
if in_weishi and buf_weishi:
    valid = batch_filter(buf_weishi)
    out.extend(valid)

with open("ZB.TXT","w",encoding="utf-8") as f:
    f.write("\n".join(out)+"\n")
os.remove("tmp_all.txt")
