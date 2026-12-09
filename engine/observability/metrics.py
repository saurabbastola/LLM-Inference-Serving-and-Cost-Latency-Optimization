"""
Metrics collection for observability.
Supports Prometheus metrics and cost tracking.
"""

import time
from collections import defaultdict
from typing import Any, Dict, List
from dataclasses import dataclass, field


@dataclass
class RequestMetrics:
    """Metrics for a single request."""
    prompt_tokens: int
    generated_tokens: int
    latency_ms: float
    cache_hit: bool
    timestamp: float = field(default_factory=time.time)


class MetricsCollector:
    """
    Collects and aggregates metrics for observability.
    Supports Prometheus format output.
    """
    
    def __init__(self):
        self.requests: List[RequestMetrics] = []
        self.errors: int = 0
        self.total_requests: int = 0
        self.total_tokens_generated: int = 0
        self.total_tokens_input: int = 0
        self.cache_hits: int = 0
        self.start_time = time.time()
    
    def record_request(
        self,
        prompt_tokens: int,
        generated_tokens: int,
        latency_ms: float,
        cache_hit: bool = False,
    ) -> None:
        """Record a request metric."""
        self.requests.append(RequestMetrics(
            prompt_tokens=prompt_tokens,
            generated_tokens=generated_tokens,
            latency_ms=latency_ms,
            cache_hit=cache_hit,
        ))
        self.total_requests += 1
        self.total_tokens_generated += generated_tokens
        self.total_tokens_input += prompt_tokens
        if cache_hit:
            self.cache_hits += 1
    
    def record_error(self) -> None:
        """Record an error."""
        self.errors += 1
        self.total_requests += 1
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary statistics."""
        if not self.requests:
            return {
                "total_requests": self.total_requests,
                "errors": self.errors,
                "uptime_seconds": time.time() - self.start_time,
            }
        
        latencies = [r.latency_ms for r in self.requests]
        latencies.sort()
        
        n = len(latencies)
        p50_idx = n // 2
        p95_idx = int(n * 0.95)
        p99_idx = int(n * 0.99)
        
        total_time = sum(r.latency_ms for r in self.requests) / 1000.0  # seconds
        throughput = self.total_tokens_generated / total_time if total_time > 0 else 0
        
        return {
            "total_requests": self.total_requests,
            "total_tokens_input": self.total_tokens_input,
            "total_tokens_generated": self.total_tokens_generated,
            "errors": self.errors,
            "cache_hits": self.cache_hits,
            "cache_hit_rate": self.cache_hits / self.total_requests if self.total_requests > 0 else 0,
            "latency": {
                "p50_ms": latencies[p50_idx] if p50_idx < n else 0,
                "p95_ms": latencies[p95_idx] if p95_idx < n else 0,
                "p99_ms": latencies[p99_idx] if p99_idx < n else 0,
                "avg_ms": sum(latencies) / n if n > 0 else 0,
            },
            "throughput": {
                "tokens_per_second": throughput,
                "requests_per_second": self.total_requests / (time.time() - self.start_time) if (time.time() - self.start_time) > 0 else 0,
            },
            "uptime_seconds": time.time() - self.start_time,
        }
    
    def get_prometheus_metrics(self) -> str:
        """Get metrics in Prometheus format."""
        summary = self.get_summary()
        
        # Handle empty state (no requests yet)
        latency_p50 = summary.get('latency', {}).get('p50_ms', 0.0)
        latency_p95 = summary.get('latency', {}).get('p95_ms', 0.0)
        latency_p99 = summary.get('latency', {}).get('p99_ms', 0.0)
        throughput = summary.get('throughput', {}).get('tokens_per_second', 0.0)
        
        lines = [
            "# HELP llm_requests_total Total number of requests",
            "# TYPE llm_requests_total counter",
            f"llm_requests_total {self.total_requests}",
            "",
            "# HELP llm_errors_total Total number of errors",
            "# TYPE llm_errors_total counter",
            f"llm_errors_total {self.errors}",
            "",
            "# HELP llm_tokens_generated_total Total tokens generated",
            "# TYPE llm_tokens_generated_total counter",
            f"llm_tokens_generated_total {self.total_tokens_generated}",
            "",
            "# HELP llm_tokens_input_total Total input tokens",
            "# TYPE llm_tokens_input_total counter",
            f"llm_tokens_input_total {self.total_tokens_input}",
            "",
            "# HELP llm_cache_hits_total Total cache hits",
            "# TYPE llm_cache_hits_total counter",
            f"llm_cache_hits_total {self.cache_hits}",
            "",
            "# HELP llm_latency_p50_ms P50 latency in milliseconds",
            "# TYPE llm_latency_p50_ms gauge",
            f"llm_latency_p50_ms {latency_p50}",
            "",
            "# HELP llm_latency_p95_ms P95 latency in milliseconds",
            "# TYPE llm_latency_p95_ms gauge",
            f"llm_latency_p95_ms {latency_p95}",
            "",
            "# HELP llm_latency_p99_ms P99 latency in milliseconds",
            "# TYPE llm_latency_p99_ms gauge",
            f"llm_latency_p99_ms {latency_p99}",
            "",
            "# HELP llm_throughput_tokens_per_second Tokens per second",
            "# TYPE llm_throughput_tokens_per_second gauge",
            f"llm_throughput_tokens_per_second {throughput}",
            "",
        ]
        
        return "\n".join(lines)

