from fastapi import FastAPI
from gpt4all import GPT4All
import time
import os

WORKER_ID = os.getenv("WORKER_ID", "worker-1")
MODEL_NAME = os.getenv("MODEL_NAME", "orca-mini-3b.gguf")  # change if needed

app = FastAPI()

print(f"[{WORKER_ID}] Loading model...")
model = GPT4All(model_name=MODEL_NAME, model_path="/models")

print(f"[{WORKER_ID}] Model loaded")

@app.post("/infer")
def infer(prompt: str):
    start = time.time()

    with model.chat_session():
        response = model.generate(prompt, max_tokens=200)

    latency = round(time.time() - start, 2)
    return {
        "worker": WORKER_ID,
        "response": response,
        "latency_sec": latency
    }
