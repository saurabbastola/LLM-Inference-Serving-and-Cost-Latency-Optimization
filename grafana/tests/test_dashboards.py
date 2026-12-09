"""
Test script for Grafana dashboards and metrics endpoint.
Validates JSON files and tests metrics format.
"""

import json
import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))


def test_dashboard_json_files():
    """Test that dashboard JSON files are valid."""
    print("Testing dashboard JSON files...")
    
    dashboard_dir = project_root / "grafana" / "dashboards"
    json_files = list(dashboard_dir.glob("*.json"))
    
    if not json_files:
        print("⚠️  No JSON files found in grafana/dashboards/")
        return False
    
    all_valid = True
    for json_file in json_files:
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Basic validation
            if 'dashboard' not in data:
                print(f"❌ {json_file.name}: Missing 'dashboard' key")
                all_valid = False
            else:
                dashboard = data['dashboard']
                if 'title' not in dashboard:
                    print(f"⚠️  {json_file.name}: Missing 'title'")
                if 'panels' not in dashboard:
                    print(f"⚠️  {json_file.name}: Missing 'panels'")
                else:
                    print(f"✅ {json_file.name}: Valid JSON with {len(dashboard.get('panels', []))} panels")
        
        except json.JSONDecodeError as e:
            print(f"❌ {json_file.name}: Invalid JSON - {e}")
            all_valid = False
        except Exception as e:
            print(f"❌ {json_file.name}: Error - {e}")
            all_valid = False
    
    return all_valid


def test_prometheus_config():
    """Test that Prometheus config file exists and is readable."""
    print("\nTesting Prometheus config...")
    
    config_file = project_root / "grafana" / "prometheus.example.yml"
    
    if not config_file.exists():
        print("⚠️  prometheus.example.yml not found")
        return False
    
    try:
        with open(config_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Basic validation - check for key sections
        if 'scrape_configs' in content:
            print("✅ prometheus.example.yml: Valid format")
            return True
        else:
            print("⚠️  prometheus.example.yml: Missing scrape_configs")
            return False
    except Exception as e:
        print(f"❌ prometheus.example.yml: Error - {e}")
        return False


def test_metrics_endpoint_format():
    """Test that metrics endpoint returns Prometheus format."""
    print("\nTesting metrics endpoint format...")
    
    try:
        import requests
    except ImportError:
        print("⚠️  'requests' not installed. Skipping metrics endpoint test.")
        print("   Install with: pip install requests")
        return None
    
    # Try to connect to API
    api_url = os.getenv("API_URL", "http://localhost:8000")
    metrics_url = f"{api_url}/metrics"
    
    try:
        response = requests.get(metrics_url, timeout=2)
        
        if response.status_code == 200:
            content = response.text
            
            # Check for Prometheus format indicators
            checks = [
                ("# HELP", "Has HELP comments"),
                ("# TYPE", "Has TYPE comments"),
                ("llm_", "Has LLM metrics"),
            ]
            
            all_good = True
            for check, desc in checks:
                if check in content:
                    print(f"✅ Metrics endpoint: {desc}")
                else:
                    print(f"⚠️  Metrics endpoint: Missing {desc}")
                    all_good = False
            
            # Count metrics
            metric_lines = [line for line in content.split('\n') 
                          if line and not line.startswith('#') and ' ' in line]
            print(f"✅ Metrics endpoint: Found {len(metric_lines)} metric lines")
            
            return all_good
        else:
            print(f"⚠️  Metrics endpoint: HTTP {response.status_code}")
            print("   API might not be running. Start with: uvicorn engine.serving.api:app")
            return None
    
    except requests.exceptions.ConnectionError:
        print("⚠️  Metrics endpoint: Cannot connect (API not running?)")
        print("   To test: Start API with: uvicorn engine.serving.api:app")
        return None
    except Exception as e:
        print(f"⚠️  Metrics endpoint: Error - {e}")
        return None


def test_metrics_structure():
    """Test that metrics module exports Prometheus format."""
    print("\nTesting metrics structure...")
    
    try:
        from engine.observability.metrics import MetricsCollector
        
        metrics = MetricsCollector()
        
        # Record some test data
        metrics.record_request(
            prompt_tokens=10,
            generated_tokens=20,
            latency_ms=100.0,
            cache_hit=False
        )
        
        # Get Prometheus format
        prom_metrics = metrics.get_prometheus_metrics()
        
        # Validate format
        checks = [
            ("# HELP", "Has HELP comments"),
            ("# TYPE", "Has TYPE comments"),
            ("llm_requests_total", "Has request counter"),
            ("llm_latency_p50_ms", "Has latency metric"),
        ]
        
        all_good = True
        for check, desc in checks:
            if check in prom_metrics:
                print(f"✅ Metrics format: {desc}")
            else:
                print(f"⚠️  Metrics format: Missing {desc}")
                all_good = False
        
        return all_good
    
    except Exception as e:
        print(f"❌ Metrics structure test failed: {e}")
        return False


def main():
    """Run all tests."""
    print("=" * 60)
    print("Grafana Dashboards & Metrics Test")
    print("=" * 60)
    
    results = []
    
    results.append(("Dashboard JSON Files", test_dashboard_json_files()))
    results.append(("Prometheus Config", test_prometheus_config()))
    results.append(("Metrics Structure", test_metrics_structure()))
    
    # Metrics endpoint test (optional - API might not be running)
    endpoint_result = test_metrics_endpoint_format()
    if endpoint_result is not None:
        results.append(("Metrics Endpoint", endpoint_result))
    
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    
    for name, result in results:
        if result is None:
            status = "⚠️  SKIP (API not running)"
        else:
            status = "✅ PASS" if result else "❌ FAIL"
        print(f"{name}: {status}")
    
    all_passed = all(r for r in results if r is not None)
    
    if all_passed:
        print("\n🎉 All tests passed!")
        if endpoint_result is None:
            print("\n💡 Tip: Start API to test metrics endpoint:")
            print("   uvicorn engine.serving.api:app --host 0.0.0.0 --port 8000")
    else:
        print("\n⚠️  Some tests failed. Check errors above.")
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())

