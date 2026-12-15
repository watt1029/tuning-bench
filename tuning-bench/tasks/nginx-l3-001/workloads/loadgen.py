#!/usr/bin/env python3
"""HTTP 负载发生器：多进程 x 多线程，固定并发与时长。
输出 rps / p99_ms / errors / checksum（checksum 为响应内容 CRC32，与请求数无关）。
客户端绑核由外部 taskset 控制；多进程用于突破 GIL 瓶颈，避免客户端先于服务端饱和。"""
import argparse
import http.client
import json
import threading
import time
import zlib
from concurrent.futures import ProcessPoolExecutor


def worker(host, port, path, deadline, lat, errs, crcs):
    conn = None
    while time.perf_counter() < deadline:
        t0 = time.perf_counter()
        try:
            if conn is None:
                conn = http.client.HTTPConnection(host, port, timeout=5)
            conn.request("GET", path)
            resp = conn.getresponse()
            body = resp.read()
            if resp.status != 200:
                errs.append(resp.status)
            else:
                lat.append(time.perf_counter() - t0)
                if not crcs:
                    crcs.append(zlib.crc32(body))
            if resp.will_close:
                conn.close()
                conn = None
        except Exception:
            errs.append(1)
            try:
                if conn:
                    conn.close()
            except Exception:
                pass
            conn = None


def proc_worker(host, port, path, nthreads, deadline):
    lat, errs, crcs = [], [], []
    threads = [threading.Thread(target=worker, args=(host, port, path, deadline, lat, errs, crcs))
               for _ in range(nthreads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return lat, len(errs), (crcs[0] if crcs else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8089)
    ap.add_argument("--path", default="/data.bin")
    ap.add_argument("--concurrency", type=int, default=16)
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--duration", type=float, default=2.0)
    a = ap.parse_args()
    per = max(1, a.concurrency // a.procs)
    deadline = time.perf_counter() + a.duration
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=a.procs) as ex:
        futs = [ex.submit(proc_worker, a.host, a.port, a.path, per, deadline)
                for _ in range(a.procs)]
        results = [f.result() for f in futs]
    wall = time.perf_counter() - t0
    lat = sorted(x for r in results for x in r[0])
    nerr = sum(r[1] for r in results)
    crc = next((r[2] for r in results if r[2] is not None), None)
    p99 = lat[min(len(lat) - 1, int(0.99 * len(lat)))] * 1000 if lat else None
    print(json.dumps({"rps": len(lat) / wall, "p99_ms": p99,
                      "errors": nerr, "checksum": crc}))


if __name__ == "__main__":
    main()