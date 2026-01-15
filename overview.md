================================================================================
DISTRIBUTED LLM INFERENCE PLATFORM - OVERVIEW
================================================================================

PROJECT DESCRIPTION
================================================================================
This is a production-style distributed inference system for serving local LLMs
(Large Language Models) with sophisticated load balancing, response caching, 
and low-latency request handling. The system uses FastAPI for HTTP interfaces, 
Redis for caching and communication, and GPT4All for local CPU-based LLM inference.

The application is designed for horizontal scalability - multiple worker nodes 
can process inference requests in parallel, while a gateway node provides a 
unified API endpoint and intelligent request routing.


ARCHITECTURE
================================================================================
┌─────────────┐
│   Client    │ (sends inference requests)
└──────┬──────┘
       │
       ▼
┌─────────────────────────────┐
│   API Gateway (8000)        │ (FastAPI, load balancing, caching)
│   - Round-robin routing     │
│   - Redis caching           │
└──────┬──────────────────────┘
       │
       ├─────────────────┬──────────────────┐
       ▼                 ▼                  ▼
┌────────────────┐ ┌────────────────┐ ┌───────────────┐
│ Redis Cache    │ │ Worker 1 (8001)│ │ Worker 2 (8002)│
│ (6379)         │ │ LLM Inference  │ │ LLM Inference │
└────────────────┘ └────────────────┘ └───────────────┘


COMPONENTS
================================================================================

1. GATEWAY (gateway/main.py)
   - FastAPI application running on port 8000
   - Provides /generate endpoint accepting prompt and model parameters
   - Implements round-robin load balancing across worker nodes
   - Checks Redis cache before routing to workers
   - Caches responses in Redis with 1-hour TTL
   - Returns response along with metadata (source, worker ID, latency)

2. WORKERS (workers/worker.py)
   - FastAPI applications running on ports 8001, 8002 (and more if scaled)
   - Each worker loads the LLM model into memory at startup
   - Provides /infer endpoint for processing prompts
   - Uses GPT4All library for CPU-based inference
   - Generates responses with max_tokens=200
   - Returns response with worker ID and inference latency

3. REDIS CACHE (Docker service)
   - Stores inference results to avoid redundant computations
   - Enables fast response times for repeated queries
   - Stores results with 3600-second (1-hour) expiration

4. COMMON UTILITIES (common/utils.py)
   - hash_prompt() function: Creates SHA256 hashes of prompt+model combinations
   - Used as cache keys to identify unique inference requests


TECHNOLOGY STACK
================================================================================
- Python 3.10
- FastAPI: Web framework for building HTTP APIs
- Uvicorn: ASGI application server
- Redis: In-memory data store for caching
- GPT4All: Framework for running LLMs locally (CPU-only)
- GGUF Models: Quantized model format (Meta-Llama-3-8B-Instruct.Q4_0.gguf)


DEPENDENCIES
================================================================================
From requirements.txt:
- fastapi: Modern Python web framework
- uvicorn: ASGI server
- redis: Python Redis client
- gpt4all: Local LLM inference library
- requests: HTTP library for inter-service communication


FILE STRUCTURE
================================================================================
├── docker-compose.yml          # Docker orchestration config
├── Readme.md                   # Basic project documentation
├── requirements.txt            # Python dependencies
├── common/
│   └── utils.py               # Shared utility functions (hash_prompt)
├── gateway/
│   ├── Dockerfile             # Container definition for gateway
│   └── main.py                # Gateway application
├── workers/
│   ├── Dockerfile             # Container definition for workers
│   └── worker.py              # Worker application
└── models/
    └── Meta-Llama-3-8B-Instruct.Q4_0.gguf  # LLM model file


HOW TO RUN WITHOUT DOCKER
================================================================================

PREREQUISITES
- Python 3.10 or higher installed
- Redis server installed and running
- At least 8GB RAM (for the Llama 3 8B model)
- Model file present: models/Meta-Llama-3-8B-Instruct.Q4_0.gguf

STEP 1: Install Redis
- Windows: Download and install Redis from https://github.com/microsoftarchive/redis/releases
  OR use Windows Subsystem for Linux (WSL) with `sudo apt-get install redis-server`
- macOS: brew install redis
- Linux: sudo apt-get install redis-server

STEP 2: Start Redis Server
- Windows (native): redis-server.exe
- Windows (WSL/Linux): redis-server
- macOS/Linux: redis-server

  Note: Redis will run on localhost:6379 by default

STEP 3: Install Python Dependencies
  pip install -r requirements.txt

STEP 4: Update Worker Configuration (IMPORTANT!)
The docker-compose.yml shows workers connect via "worker1" and "worker2" hostnames.
For local execution, modify gateway/main.py line with WORKERS to use localhost:

BEFORE:
  WORKERS = [
      "http://worker1:8001",
      "http://worker2:8001"
  ]

AFTER:
  WORKERS = [
      "http://localhost:8001",
      "http://localhost:8002"
  ]

Also update the Redis connection in gateway/main.py:

BEFORE:
  redis_client = redis.Redis(host="redis", port=6379, decode_responses=True)

AFTER:
  redis_client = redis.Redis(host="localhost", port=6379, decode_responses=True)

STEP 5: Start Worker 1 (in terminal/window 1)
  cd workers
  set WORKER_ID=worker-1  (or export WORKER_ID=worker-1 on Linux/macOS)
  set MODEL_NAME=Meta-Llama-3-8B-Instruct.Q4_0.gguf
  uvicorn worker:app --host 0.0.0.0 --port 8001

STEP 6: Start Worker 2 (in terminal/window 2)
  cd workers
  set WORKER_ID=worker-2  (or export WORKER_ID=worker-2 on Linux/macOS)
  set MODEL_NAME=Meta-Llama-3-8B-Instruct.Q4_0.gguf
  uvicorn worker:app --host 0.0.0.0 --port 8002

STEP 7: Start Gateway (in terminal/window 3)
  cd gateway
  uvicorn main:app --host 0.0.0.0 --port 8000

STEP 8: Send Inference Requests
Using curl:
  curl -X POST "http://localhost:8000/generate?prompt=Hello%20world&model=gpt4all"

Using Python:
  import requests
  response = requests.post(
      "http://localhost:8000/generate",
      params={"prompt": "Hello world", "model": "gpt4all"}
  )
  print(response.json())

Expected Response:
  {
      "source": "worker",
      "worker": "worker-1",
      "latency_sec": 2.45,
      "response": "Hello! How can I help you today?"
  }

On subsequent identical requests, you'll see:
  {
      "source": "cache",
      "response": "Hello! How can I help you today?"
  }


WORKFLOW EXPLANATION
================================================================================

1. Client sends: POST /generate?prompt="What is AI?"&model="gpt4all"

2. Gateway receives request and:
   - Creates cache key by hashing prompt + model name
   - Checks Redis for cached response
   
3a. If cached:
   - Returns cached response immediately with source="cache"
   
3b. If not cached:
   - Selects next worker using round-robin (worker1 → worker2 → worker1...)
   - Sends inference request to selected worker
   - Worker loads model (already loaded) and generates response
   - Worker returns response with latency information
   - Gateway stores response in Redis with 1-hour expiration
   - Gateway returns response with source="worker" and worker ID

4. Response is delivered to client with:
   - source: "cache" or "worker" (indicates if it was cached)
   - response: The actual LLM-generated text
   - worker: Which worker processed it (if not cached)
   - latency_sec: How long inference took (if not cached)


KEY FEATURES
================================================================================

1. Load Balancing
   - Round-robin distribution across multiple worker nodes
   - Prevents any single worker from becoming a bottleneck

2. Caching
   - Redis-based response caching reduces redundant computations
   - 1-hour TTL prevents stale responses
   - Significant latency reduction for repeated queries

3. Scalability
   - Easily add more workers by running additional instances on different ports
   - Just update WORKERS list in gateway/main.py to include new workers

4. Fault Tolerance
   - If one worker goes down, requests are still routed to others
   - Gateway attempts to maintain service even with partial worker failures

5. CPU-Only Inference
   - No GPU required (though one would speed up inference significantly)
   - Uses quantized GGUF models for memory efficiency


PERFORMANCE NOTES
================================================================================

- First inference request: 2-5 seconds (model is in memory, but generation takes time)
- Subsequent identical requests: <10ms (served from Redis cache)
- Inference time depends on:
  * Prompt complexity
  * Model size (8B parameters = ~15 minutes per 200 tokens on CPU)
  * System CPU cores and RAM
  * max_tokens parameter (currently set to 200)

For better performance:
- Use a GPU for inference (modify GPT4All initialization)
- Reduce max_tokens in worker.py if responses are too slow
- Use smaller models (though current Llama 3 8B is already quantized)
- Add more workers to parallelize load


TROUBLESHOOTING
================================================================================

Problem: Workers fail to connect to models
Solution: Ensure model file exists at models/Meta-Llama-3-8B-Instruct.Q4_0.gguf

Problem: Redis connection errors
Solution: Make sure Redis is running on localhost:6379
  Test with: redis-cli ping (should return PONG)

Problem: Port already in use
Solution: 
  - Gateway (8000): Change --port flag or kill process using lsof -i :8000 (Linux/macOS)
  - Workers (8001, 8002): Adjust port numbers and WORKERS list accordingly

Problem: Memory errors when loading model
Solution: 
  - Close other applications to free RAM
  - Use a smaller model if available
  - Reduce max_tokens in worker.py

Problem: Slow inference on CPU
Solution:
  - This is expected behavior on CPU
  - Consider using GPU if available
  - Caching helps significantly for repeated queries


NEXT STEPS / ENHANCEMENTS
================================================================================

Possible improvements:
1. Add model selection endpoint to support multiple models
2. Implement request queuing for better concurrency handling
3. Add prometheus metrics for monitoring worker performance
4. Implement model unloading/swapping for memory efficiency
5. Add authentication/authorization to the API gateway
6. Implement request timeout handling
7. Add health check endpoints for worker nodes
8. Consider async inference with job polling instead of synchronous requests
9. Add batch inference support for multiple prompts at once
10. Implement circuit breaker pattern for better fault tolerance

================================================================================
End of Overview
================================================================================
