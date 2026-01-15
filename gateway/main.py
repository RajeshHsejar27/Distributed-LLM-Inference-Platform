
from fastapi import FastAPI
import redis
import requests
from common.utils import hash_prompt

app = FastAPI()

WORKERS = [
    "http://worker1:8001",
    "http://worker2:8001"
]
redis_client = redis.Redis(host="redis", port=6379, decode_responses=True)


current_worker = 0

def get_next_worker():
    global current_worker
    worker = WORKERS[current_worker % len(WORKERS)]
    current_worker += 1
    return worker

@app.post("/generate")
def generate(prompt: str, model: str = "gpt4all"):
    cache_key = hash_prompt(prompt, model)

    cached = redis_client.get(cache_key)
    if cached:
        return {
            "source": "cache",
            "response": cached
        }

    worker = get_next_worker()
    res = requests.post(
        f"{worker}/infer",
        params={"prompt": prompt}
    ).json()

    redis_client.setex(cache_key, 3600, res["response"])

    return {
        "source": "worker",
        "worker": res["worker"],
        "latency_sec": res["latency_sec"],
        "response": res["response"]
    }
