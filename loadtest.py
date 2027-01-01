"""Load test the gateway itself, using mock replies so no API quota is used.

    python loadtest.py --requests 500 --concurrency 20
"""
import argparse
import asyncio
import time

import httpx

from app import config


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8001")
    parser.add_argument("--requests", type=int, default=500)
    parser.add_argument("--concurrency", type=int, default=20)
    args = parser.parse_args()
    auth = ("load", config.APP_PASSWORD) if config.APP_PASSWORD else None
    limit = asyncio.Semaphore(args.concurrency)
    times, errors = [], 0

    async with httpx.AsyncClient(base_url=args.url, auth=auth, timeout=30) as client:
        check = await client.post("/chat", json={"message": "check"}, headers={"x-user-id": "check"})
        if check.status_code != 200 or check.json()["model"] != "mock":
            print("Stopped: the server must be running in mock mode (MOCK_MODE=1).")
            return
        run_id = int(time.time())

        async def one(number):
            nonlocal errors
            async with limit:
                start = time.perf_counter()
                try:
                    response = await client.post("/chat", json={"message": f"q{number}"}, headers={"x-user-id": f"u{run_id}-{number}"})
                    response.raise_for_status()
                    times.append((time.perf_counter() - start) * 1000)
                except httpx.HTTPError:
                    errors += 1

        began = time.perf_counter()
        await asyncio.gather(*(one(n) for n in range(args.requests)))
        total = time.perf_counter() - began

    times.sort()
    print(f"Requests: {args.requests}  Concurrency: {args.concurrency}  Errors: {errors}")
    if times:
        print(f"Throughput: {len(times) / total:.0f} requests/s")
        print(f"Latency p50: {times[len(times) // 2]:.0f} ms   p95: {times[int(len(times) * 0.95)]:.0f} ms")


if __name__ == "__main__":
    asyncio.run(main())
