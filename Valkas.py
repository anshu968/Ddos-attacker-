#!/usr/bin/env python3
"""
High-concurrency HTTP load tester - for authorised testing only.
Use ONLY against servers you own or have written permission to test.
"""

import asyncio
import aiohttp
import time
import argparse
import sys

class AggressiveTester:
    def __init__(self, url: str, concurrency: int, timeout: int = 5):
        self.url = url
        self.concurrency = concurrency
        self.timeout = timeout
        self.success = 0
        self.failure = 0
        self.block_responses = {429, 403, 503}

    async def fetch(self, session: aiohttp.ClientSession, semaphore: asyncio.Semaphore, i: int):
        async with semaphore:
            try:
                async with session.get(self.url, timeout=self.timeout) as resp:
                    status = resp.status
                    if status in self.block_responses:
                        return i, status, "BLOCKED"
                    return i, status, "SUCCESS"
            except asyncio.TimeoutError:
                return i, 0, "TIMEOUT"
            except aiohttp.ClientConnectionError:
                return i, 0, "CONN_REFUSED"
            except Exception as e:
                return i, 0, f"ERROR: {str(e)[:50]}"

    async def run(self):
        print(f"🔥 Starting AGGRESSIVE concurrency test")
        print(f"   Target: {self.url}")
        print(f"   Concurrent requests: {self.concurrency}")
        print(f"   Timeout per request: {self.timeout}s")
        print("\nPress Ctrl+C to stop early.\n")

        connector = aiohttp.TCPConnector(limit=0, limit_per_host=self.concurrency, force_close=True)
        semaphore = asyncio.Semaphore(self.concurrency)

        async with aiohttp.ClientSession(connector=connector) as session:
            tasks = [self.fetch(session, semaphore, i) for i in range(self.concurrency)]
            start = time.time()
            results = await asyncio.gather(*tasks)
            elapsed = time.time() - start

        for idx, status, reason in results:
            if "SUCCESS" in reason and status < 400:
                self.success += 1
            else:
                self.failure += 1
                if status in self.block_responses:
                    print(f"⚠️  Request {idx} blocked: HTTP {status}")

        total = self.success + self.failure
        print(f"\n📊 Completed in {elapsed:.2f}s")
        print(f"   Success: {self.success} ({self.success/total*100:.1f}%)")
        print(f"   Failures: {self.failure} ({self.failure/total*100:.1f}%)")
        if self.failure > 0:
            print("\n🔒 Your dashboard likely triggered IP blocking or rate limiting.")
        else:
            print("\n✅ Server handled all requests without blocking.")

def main():
    parser = argparse.ArgumentParser(description="High-concurrency HTTP tester")
    parser.add_argument("-u", "--url", required=True, help="Target URL")
    parser.add_argument("-c", "--concurrency", type=int, default=1000, help="Number of concurrent requests (default: 1000)")
    parser.add_argument("-t", "--timeout", type=int, default=5, help="Request timeout in seconds")
    args = parser.parse_args()

    print("="*70)
    print("⚠️  WARNING: This tool sends a large number of concurrent HTTP requests.")
    print("    Only use against servers you own or have explicit written permission.")
    print("    Unauthorised use may violate laws and terms of service.")
    print("="*70)
    confirm = input(f"\nTest {args.concurrency} concurrent requests to {args.url}? Type 'YES' to confirm: ")
    if confirm.upper() != "YES":
        print("Exiting.")
        return

    tester = AggressiveTester(args.url, args.concurrency, args.timeout)
    asyncio.run(tester.run())

if __name__ == "__main__":
    main()
