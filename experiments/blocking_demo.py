"""Show how a blocking call inside async code stalls the event loop."""

import asyncio
import time

import httpx2
from fastapi import FastAPI

DELAY = 0.5
app = FastAPI()


@app.get("/async-blocking")
async def async_blocking() -> None:
    time.sleep(DELAY)  # noqa: ASYNC251 - deliberately wrong


@app.get("/async-ok")
async def async_ok() -> None:
    await asyncio.sleep(DELAY)


@app.get("/sync-def")
def sync_def() -> None:  # runs in the thread pool
    time.sleep(DELAY)


async def measure(client: httpx2.AsyncClient, path: str, count: int = 5) -> float:
    start = time.perf_counter()
    async with asyncio.TaskGroup() as group:
        for _ in range(count):
            group.create_task(client.get(path))
    return time.perf_counter() - start


async def main() -> None:
    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(transport=transport, base_url="http://test") as client:
        for path in ("/async-blocking", "/async-ok", "/sync-def"):
            print(f"{path:16} {await measure(client, path):.2f}s")

    try:
        async with asyncio.timeout(0.1):
            await asyncio.sleep(1)
    except TimeoutError:
        print("timeout: the waiting task was cancelled")


if __name__ == "__main__":
    asyncio.run(main())
