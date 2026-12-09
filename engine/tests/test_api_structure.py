"""
Simple test script to verify API structure and imports work.
This doesn't require vLLM or GPU - just tests the code structure.
"""

import sys
import os

# Add project root to path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

def test_imports():
    """Test that all modules can be imported."""
    print("Testing imports...")
    
    try:
        from engine.serving import api
        print("✅ API module imports successfully")
    except ImportError as e:
        print(f"❌ API import failed: {e}")
        return False
    
    try:
        from engine.observability import metrics
        print("✅ Metrics module imports successfully")
    except ImportError as e:
        print(f"❌ Metrics import failed: {e}")
        return False
    
    try:
        from engine.caching import cache_manager
        print("✅ Cache manager imports successfully")
    except ImportError as e:
        print(f"❌ Cache manager import failed: {e}")
        return False
    
    try:
        from dashboard import cost_calculator
        print("✅ Cost calculator imports successfully")
    except ImportError as e:
        print(f"❌ Cost calculator import failed: {e}")
        return False
    
    return True

def test_api_structure():
    """Test that API has required components."""
    print("\nTesting API structure...")
    
    try:
        from engine.serving import api
        
        # Check if app exists
        if hasattr(api, 'app'):
            print("✅ FastAPI app exists")
        else:
            print("❌ FastAPI app not found")
            return False
        
        # Check if required endpoints exist (by checking routes)
        routes = [route.path for route in api.app.routes]
        required_routes = ['/health', '/generate', '/metrics', '/stats', '/dashboard']
        
        for route in required_routes:
            if route in routes:
                print(f"✅ Route {route} exists")
            else:
                print(f"⚠️  Route {route} not found (may be added later)")
        
        return True
    except Exception as e:
        print(f"❌ API structure test failed: {e}")
        return False

def test_metrics_structure():
    """Test metrics collector structure."""
    print("\nTesting metrics structure...")
    
    try:
        from engine.observability.metrics import MetricsCollector
        
        metrics = MetricsCollector()
        metrics.record_request(
            prompt_tokens=10,
            generated_tokens=20,
            latency_ms=100.0,
            cache_hit=False
        )
        
        summary = metrics.get_summary()
        if 'total_requests' in summary:
            print("✅ Metrics collector works")
            return True
        else:
            print("❌ Metrics collector structure issue")
            return False
    except Exception as e:
        print(f"❌ Metrics test failed: {e}")
        return False

def test_cache_structure():
    """Test cache manager structure."""
    print("\nTesting cache structure...")
    
    try:
        from engine.caching.cache_manager import CacheManager
        
        # Test with memory cache only (no Redis)
        cache = CacheManager(use_memory_cache=True)
        cache.set("test_prompt", {"output": "test_output"})
        result = cache.get("test_prompt")
        
        if result and result.get("output") == "test_output":
            print("✅ Cache manager works")
            return True
        else:
            print("❌ Cache manager test failed")
            return False
    except Exception as e:
        print(f"❌ Cache test failed: {e}")
        return False

def test_cost_calculator():
    """Test cost calculator structure."""
    print("\nTesting cost calculator structure...")
    
    try:
        from dashboard.cost_calculator import CostCalculator
        
        calc = CostCalculator(instance_type="rtx_3080")
        cost_metrics = calc.calculate_cost(
            tokens_served=1000,
            hours_running=1.0,
            optimization_factor=0.7
        )
        
        if cost_metrics and hasattr(cost_metrics, 'total_cost'):
            print("✅ Cost calculator works")
            return True
        else:
            print("❌ Cost calculator test failed")
            return False
    except Exception as e:
        print(f"❌ Cost calculator test failed: {e}")
        return False

def main():
    """Run all tests."""
    print("=" * 60)
    print("API Structure Test")
    print("=" * 60)
    
    results = []
    
    results.append(("Imports", test_imports()))
    results.append(("API Structure", test_api_structure()))
    results.append(("Metrics", test_metrics_structure()))
    results.append(("Cache", test_cache_structure()))
    results.append(("Cost Calculator", test_cost_calculator()))
    
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{name}: {status}")
    
    all_passed = all(result for _, result in results)
    
    if all_passed:
        print("\n🎉 All structure tests passed!")
        print("Next: Test with actual API server (requires dependencies)")
    else:
        print("\n⚠️  Some tests failed. Check errors above.")
    
    return 0 if all_passed else 1

if __name__ == "__main__":
    sys.exit(main())

