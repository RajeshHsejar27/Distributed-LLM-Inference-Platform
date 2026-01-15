import hashlib

def hash_prompt(prompt: str, model: str) -> str:
    key = f"{model}:{prompt}"
    return hashlib.sha256(key.encode()).hexdigest()
