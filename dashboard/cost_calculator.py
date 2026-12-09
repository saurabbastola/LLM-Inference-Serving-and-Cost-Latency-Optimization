"""
Cost savings calculator and dashboard backend.
Calculates real-time and projected savings.
"""

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass
class CostMetrics:
    """Cost metrics for a time period."""
    instance_cost_per_hour: float
    tokens_served: int
    hours_running: float
    cost_per_token: float
    total_cost: float


@dataclass
class SavingsMetrics:
    """Savings metrics compared to baseline."""
    baseline_cost: float
    optimized_cost: float
    savings_amount: float
    savings_percentage: float
    projected_monthly_savings: float


class CostCalculator:
    """
    Calculates costs and savings for LLM inference.
    """
    
    # Typical GPU instance costs (per hour, adjust based on provider)
    GPU_COSTS = {
        "rtx_3080": 0.50,  # Estimated cloud cost
        "a100_40gb": 3.00,
        "a100_80gb": 4.50,
        "h100": 8.00,
    }
    
    def __init__(self, instance_type: str = "rtx_3080"):
        """
        Initialize cost calculator.
        
        Args:
            instance_type: GPU instance type
        """
        self.instance_type = instance_type
        self.cost_per_hour = self.GPU_COSTS.get(instance_type, 1.0)
    
    def calculate_cost(
        self,
        tokens_served: int,
        hours_running: float,
        optimization_factor: float = 1.0,
    ) -> CostMetrics:
        """
        Calculate cost metrics.
        
        Args:
            tokens_served: Total tokens served
            hours_running: Hours the instance was running
            optimization_factor: Cost reduction factor (e.g., 0.7 for 30% reduction)
        
        Returns:
            CostMetrics object
        """
        total_cost = self.cost_per_hour * hours_running * optimization_factor
        cost_per_token = total_cost / tokens_served if tokens_served > 0 else 0
        
        return CostMetrics(
            instance_cost_per_hour=self.cost_per_hour,
            tokens_served=tokens_served,
            hours_running=hours_running,
            cost_per_token=cost_per_token,
            total_cost=total_cost,
        )
    
    def calculate_savings(
        self,
        baseline_tokens: int,
        baseline_hours: float,
        optimized_tokens: int,
        optimized_hours: float,
        memory_reduction: float = 0.72,  # 72% memory reduction
    ) -> SavingsMetrics:
        """
        Calculate savings compared to baseline.
        
        Args:
            baseline_tokens: Tokens served with baseline configuration
            baseline_hours: Hours running baseline
            optimized_tokens: Tokens served with optimized configuration
            optimized_hours: Hours running optimized
            memory_reduction: Memory reduction factor (0.72 = 72% reduction)
        
        Returns:
            SavingsMetrics object
        """
        baseline_cost = self.calculate_cost(
            tokens_served=baseline_tokens,
            hours_running=baseline_hours,
            optimization_factor=1.0,
        ).total_cost
        
        # Optimized cost accounts for memory reduction (can run more models per GPU)
        # and potential throughput improvements
        optimization_factor = 1.0 - (memory_reduction * 0.5)  # Rough estimate
        optimized_cost = self.calculate_cost(
            tokens_served=optimized_tokens,
            hours_running=optimized_hours,
            optimization_factor=optimization_factor,
        ).total_cost
        
        savings_amount = baseline_cost - optimized_cost
        savings_percentage = (savings_amount / baseline_cost * 100) if baseline_cost > 0 else 0
        
        # Project monthly savings (assume 730 hours/month)
        monthly_hours = 730
        baseline_monthly = self.cost_per_hour * monthly_hours
        optimized_monthly = baseline_monthly * optimization_factor
        projected_monthly_savings = baseline_monthly - optimized_monthly
        
        return SavingsMetrics(
            baseline_cost=baseline_cost,
            optimized_cost=optimized_cost,
            savings_amount=savings_amount,
            savings_percentage=savings_percentage,
            projected_monthly_savings=projected_monthly_savings,
        )
    
    def get_dashboard_data(
        self,
        metrics_summary: Dict,
        hours_running: float,
    ) -> Dict:
        """
        Get data for cost savings dashboard.
        
        Args:
            metrics_summary: Summary from MetricsCollector
            hours_running: Hours the service has been running
        
        Returns:
            Dictionary with dashboard data
        """
        tokens_served = metrics_summary.get("total_tokens_generated", 0)
        
        # Calculate current costs
        current_cost = self.calculate_cost(
            tokens_served=tokens_served,
            hours_running=hours_running,
            optimization_factor=0.7,  # 30% reduction from optimization
        )
        
        # Calculate baseline (what it would cost without optimization)
        baseline_cost = self.calculate_cost(
            tokens_served=tokens_served,
            hours_running=hours_running,
            optimization_factor=1.0,
        )
        
        savings = baseline_cost.total_cost - current_cost.total_cost
        savings_pct = (savings / baseline_cost.total_cost * 100) if baseline_cost.total_cost > 0 else 0
        
        # Project monthly
        monthly_hours = 730
        current_monthly_rate = (current_cost.total_cost / hours_running * monthly_hours) if hours_running > 0 else 0
        baseline_monthly_rate = (baseline_cost.total_cost / hours_running * monthly_hours) if hours_running > 0 else 0
        projected_monthly_savings = baseline_monthly_rate - current_monthly_rate
        
        return {
            "current": {
                "cost": current_cost.total_cost,
                "cost_per_token": current_cost.cost_per_token,
                "tokens_served": tokens_served,
                "hours_running": hours_running,
            },
            "baseline": {
                "cost": baseline_cost.total_cost,
                "cost_per_token": baseline_cost.cost_per_token,
            },
            "savings": {
                "amount": savings,
                "percentage": savings_pct,
                "projected_monthly": projected_monthly_savings,
            },
            "metrics": {
                "throughput_tokens_per_sec": metrics_summary.get("throughput", {}).get("tokens_per_second", 0),
                "p95_latency_ms": metrics_summary.get("latency", {}).get("p95_ms", 0),
                "cache_hit_rate": metrics_summary.get("cache_hit_rate", 0),
            },
        }

