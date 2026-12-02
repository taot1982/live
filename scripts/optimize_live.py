# -*- coding: utf-8 -*-
import os
import time
import concurrent.futures
import requests

FILE_PATH = "live.txt"
KEYWORD = "备用"          # 匹配：备用·央视频道、备用·卫视频道
DROP_DEAD = True         # True 删除失效源；False 放本组末尾
MAX_WORKERS = 12
TIMEOUT = 3.0
TEST_TOTAL_TIMEOUT = 20.0

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0.0.0 Safari/537.36"
}


def read_lines(path):
    for enc in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            with open(path, "r", encoding=enc) as f:
                return [x.rstrip("\r\n") for x in f]
        except UnicodeDecodeError:
            continue
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return [x.rstrip("\r\n") for x in f]


def is_group_header(line):
    return line.strip().endswith(",#genre#")


def get_group_name(line):
    return line.strip().rsplit(",", 1)[0].strip()


def is_target_group(line):
    return is_group_header(line) and KEYWORD in get_group_name(line)


def parse_channel(line):
    if "," not in line:
        return None, None
    name, url = line.rsplit(",", 1)
    return name.strip(), url.strip()


def test_source(item):
    name, url = item
    t0 = time.time()
    try:
        r = requests.get(
            url,
            headers=HEADERS,
            timeout=TIMEOUT,
            stream=True,
            allow_redirects=True
        )
        cost = time.time() - t0
        ok = r.status_code in (200, 206, 301, 302, 304, 403, 405)
        r.close()
        return name, url, ok, cost
    except Exception:
        return name, url, False, 999.0


def process_group(header_line, rows):
    group_name = get_group_name(header_line)

    # 按 URL 去重，保留第一次出现的频道名
    seen = set()
    unique = []
    for name, url in rows:
        if not name or not url or url in seen:
            continue
        seen.add(url)
        unique.append((name, url))

    print(f"[{group_name}] 原始 {len(rows)}，去重后 {len(unique)}")

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futures = [ex.submit(test_source, x) for x in unique]
        try:
            for fut in concurrent.futures.as_completed(futures, timeout=TEST_TOTAL_TIMEOUT):
                results.append(fut.result())
        except concurrent.futures.TimeoutError:
            for fut in futures:
                if not fut.done():
                    results.append(fut.result())

    ok = [x for x in results if x[2]]
    bad = [x for x in results if not x[2]]
    ok.sort(key=lambda x: x[3])

    final = ok if DROP_DEAD else ok + bad

    out = [header_line]
    for name, url, _, _ in final:
        out.append(f"{name},{url}")

    print(f"[{group_name}] 有效 {len(ok)}，失效 {len(bad)}")
    return out


def main():
    if not os.path.exists(FILE_PATH):
        print(f"{FILE_PATH} 不存在")
        return

    lines = read_lines(FILE_PATH)
    output = []
    current_header = None
    current_rows = []

    def flush():
        nonlocal current_header, current_rows
        if current_header is not None:
            output.extend(process_group(current_header, current_rows))
        current_header = None
        current_rows = []

    for line in lines:
        s = line.strip()
        if is_group_header(line):
            flush()
            if is_target_group(line):
                current_header = line
                current_rows = []
            else:
                # 非目标分组：原样保留头
                output.append(line)
        elif current_header is not None:
            if s:
                name, url = parse_channel(line)
                current_rows.append((name, url))
        else:
            output.append(line)

    flush()

    with open(FILE_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(output) + "\n")

    print("处理完成，其他分组保持原样")


if __name__ == "__main__":
    main()
