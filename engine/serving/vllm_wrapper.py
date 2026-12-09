"""
vLLM integration for high-throughput LLM serving.
Supports dynamic batching, KV-cache, and efficient inference.
"""

import os
from typing import Any, Dict, List, Optional

try:
    from vllm import LLM, SamplingParams
    VLLM_AVAILABLE = True
except ImportError:
    VLLM_AVAILABLE = False
    LLM = None
    SamplingParams = None


class VLLMEngine:
    """
    Wrapper around vLLM for production serving.
    Handles model loading, batching, and inference.
    """
    
    def __init__(
        self,
        model_name: str,
        tensor_parallel_size: int = 1,
        gpu_memory_utilization: float = 0.9,
        max_model_len: Optional[int] = None,
        quantization: Optional[str] = None,  # "awq", "gptq", "squeezellm"
        trust_remote_code: bool = False,
    ):
        """
        Initialize vLLM engine.
        
        Args:
            model_name: HuggingFace model ID or path
            tensor_parallel_size: Number of GPUs for tensor parallelism
            gpu_memory_utilization: GPU memory utilization (0.0-1.0)
            max_model_len: Maximum sequence length
            quantization: Quantization method (awq, gptq, squeezellm)
            trust_remote_code: Trust remote code in model
        """
        if not VLLM_AVAILABLE:
            raise ImportError(
                "vLLM not installed. Install with: pip install vllm"
            )
        
        self.model_name = model_name
        self.engine = None
        self.config = {
            "tensor_parallel_size": tensor_parallel_size,
            "gpu_memory_utilization": gpu_memory_utilization,
            "trust_remote_code": trust_remote_code,
        }
        
        if max_model_len:
            self.config["max_model_len"] = max_model_len
        
        if quantization:
            self.config["quantization"] = quantization
    
    def load(self) -> None:
        """Load the model into vLLM engine."""
        if self.engine is None:
            self.engine = LLM(model=self.model_name, **self.config)
    
    def generate(
        self,
        prompts: List[str],
        max_tokens: int = 64,
        temperature: float = 0.7,
        top_p: float = 0.95,
        stop: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Generate text for a batch of prompts.
        
        Args:
            prompts: List of input prompts
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            top_p: Top-p sampling parameter
            stop: Stop sequences
        
        Returns:
            List of generation results with text and metadata
        """
        if self.engine is None:
            self.load()
        
        sampling_params = SamplingParams(
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            stop=stop,
        )
        
        outputs = self.engine.generate(prompts, sampling_params)
        
        results = []
        for output in outputs:
            results.append({
                "text": output.outputs[0].text,
                "prompt": output.prompt,
                "prompt_tokens": len(output.prompt_token_ids),
                "generated_tokens": len(output.outputs[0].token_ids),
                "finish_reason": output.outputs[0].finish_reason,
            })
        
        return results
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the loaded model."""
        if self.engine is None:
            return {"status": "not_loaded"}
        
        return {
            "model_name": self.model_name,
            "tensor_parallel_size": self.config.get("tensor_parallel_size", 1),
            "gpu_memory_utilization": self.config.get("gpu_memory_utilization", 0.9),
            "max_model_len": self.config.get("max_model_len", "default"),
        }


def create_engine(
    model_name: str,
    **kwargs
) -> VLLMEngine:
    """
    Factory function to create a vLLM engine.
    
    Args:
        model_name: HuggingFace model ID or path
        **kwargs: Additional arguments for VLLMEngine
    
    Returns:
        VLLMEngine instance
    """
    return VLLMEngine(model_name=model_name, **kwargs)

