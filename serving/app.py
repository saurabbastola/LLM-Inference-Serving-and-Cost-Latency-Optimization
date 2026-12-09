from typing import Any, Dict, Optional

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="LLM Serving Stub", version="0.1.0")


class GenerateRequest(BaseModel):
	prompt: str
	max_new_tokens: int = 64
	temperature: float = 0.7


class GenerateResponse(BaseModel):
	output: str
	runtime: str = "stub"


@app.get("/health")
async def health() -> Dict[str, str]:
	return {"status": "ok"}


@app.post("/generate", response_model=GenerateResponse)
async def generate(req: GenerateRequest) -> GenerateResponse:
	# Placeholder: in the next phase we will wire this to vLLM/Triton or transformers
	stub_output = f"[STUB] echo: {req.prompt[:120]}"
	return GenerateResponse(output=stub_output)
