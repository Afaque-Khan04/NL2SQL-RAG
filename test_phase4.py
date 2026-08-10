"""
Phase 4 Test Script: FastAPI Backend Endpoint Verification.
Uses fastapi.testclient.TestClient to test /, /health, /query, /transcribe, and /query_audio.
"""

import io
import math
import struct
import sys
import wave
from pathlib import Path

# Add project root directory to sys.path
sys.path.insert(0, str(Path(__file__).parent))
sys.stdout.reconfigure(encoding='utf-8')

# pyrefly: ignore [missing-import]
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def create_sample_wav_bytes(duration_sec: float = 1.5, sample_rate: int = 16000) -> bytes:
    """Generate a clean PCM WAV audio byte stream for testing STT endpoint."""
    num_samples = int(duration_sec * sample_rate)
    buf = io.BytesIO()
    
    with wave.open(buf, 'wb') as wav_file:
        wav_file.setnchannels(1)      # Mono
        wav_file.setsampwidth(2)      # 16-bit PCM
        wav_file.setframerate(sample_rate)
        
        samples = []
        for i in range(num_samples):
            value = int(32767.0 * 0.3 * math.sin(2.0 * math.pi * 440.0 * i / sample_rate))
            samples.append(struct.pack('<h', value))
            
        wav_file.writeframes(b''.join(samples))
        
    return buf.getvalue()


def run_phase4_tests():
    print("==================================================")
    print(" PHASE 4 TEST 1: Root UI Page (GET /)")
    print("==================================================")
    resp = client.get("/")
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    assert "Advanced RAG System" in resp.text, "Index HTML content missing"
    print("GET / -> Status 200 OK (HTML UI Served)")

    print("\n==================================================")
    print(" PHASE 4 TEST 2: Health Check (GET /health)")
    print("==================================================")
    resp = client.get("/health")
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    data = resp.json()
    print(f"GET /health -> Status 200 OK | Response: {data}")

    print("\n==================================================")
    print(" PHASE 4 TEST 3: Text Query Endpoint (POST /query)")
    print("==================================================")
    query_payload = {"query": "Find me the product with the highest sales in the northern region"}
    resp = client.post("/query", json=query_payload)
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    qdata = resp.json()
    print(f"Query: '{qdata['query']}'")
    print(f"Intent: {qdata['intent'].upper()}")
    print(f"Answer:\n{qdata['answer']}")
    print(f"Execution Time: {qdata['execution_time_ms']} ms")

    print("\n==================================================")
    print(" PHASE 4 TEST 4: Validation Error Handling")
    print("==================================================")
    resp = client.post("/query", json={"query": "   "})
    assert resp.status_code == 400, f"Expected 400, got {resp.status_code}"
    print(f"Empty query returned expected 400 Bad Request: {resp.json()}")

    print("\n==================================================")
    print(" PHASE 4 TEST 5: Audio Transcribe (POST /transcribe)")
    print("==================================================")
    wav_bytes = create_sample_wav_bytes()
    files = {"file": ("test.wav", wav_bytes, "audio/wav")}
    resp = client.post("/transcribe", files=files)
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    tdata = resp.json()
    print(f"Transcribed Text: '{tdata['text']}' (Lang={tdata['language']}, Duration={tdata['duration']}s)")

    print("\n==================================================")
    print(" PHASE 4 TEST 6: Integrated Voice Query (POST /query_audio)")
    print("==================================================")
    files = {"file": ("test_voice.wav", wav_bytes, "audio/wav")}
    resp = client.post("/query_audio", files=files)
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    adata = resp.json()
    print(f"Transcribed Text: '{adata['transcribed_text']}'")
    print(f"Intent: {adata['intent'].upper()}")
    print(f"Synthesized Answer:\n{adata['answer']}")
    print(f"Execution Time: {adata['execution_time_ms']} ms")

    print("\n==================================================")
    print(" PHASE 4 FASTAPI BACKEND TESTS COMPLETED SUCCESSFULLY!")
    print("==================================================")


if __name__ == "__main__":
    run_phase4_tests()
