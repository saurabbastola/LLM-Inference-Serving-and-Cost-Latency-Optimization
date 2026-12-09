# Grafana Dashboards

Grafana dashboard configurations for LLM Inference Optimization Platform.

## Dashboards Included

1. **Cost Savings Dashboard** (`cost-savings-dashboard.json`)
   - Current vs baseline costs
   - Monthly savings projections
   - Cost per token
   - Savings percentage

2. **Performance Dashboard** (`llm-performance-dashboard.json`)
   - Latency metrics (P50, P95, P99)
   - Throughput (tokens/sec)
   - Cache hit rate
   - Request and error rates

## Setup Instructions

### Prerequisites

1. **Grafana installed** (or access to Grafana instance)
2. **Prometheus** configured to scrape metrics from API
3. **API running** with `/metrics` endpoint available

### Import Dashboards

1. **Open Grafana** → Go to Dashboards → Import
2. **Upload JSON file** → Select one of the dashboard JSON files
3. **Configure Prometheus data source** → Select your Prometheus instance
4. **Save dashboard**

### Prometheus Configuration

Add to your `prometheus.yml`:

```yaml
scrape_configs:
  - job_name: 'llm-inference-api'
    scrape_interval: 10s
    static_configs:
      - targets: ['localhost:8000']  # Your API endpoint
    metrics_path: '/metrics'
```

### API Metrics Endpoint

The API exposes metrics at: `http://localhost:8000/metrics`

Metrics are in Prometheus format and include:
- `llm_requests_total` - Total requests
- `llm_tokens_generated_total` - Total tokens generated
- `llm_latency_p50_ms` - P50 latency
- `llm_latency_p95_ms` - P95 latency
- `llm_latency_p99_ms` - P99 latency
- `llm_throughput_tokens_per_second` - Throughput
- `llm_cache_hits_total` - Cache hits
- `llm_errors_total` - Errors

## Customization

### Update Dashboard Queries

Dashboards use Prometheus queries. To customize:

1. Open dashboard in Grafana
2. Edit panel → Query tab
3. Modify PromQL queries as needed
4. Save dashboard

### Add New Panels

1. Click "Add panel" in dashboard
2. Select visualization type
3. Configure Prometheus query
4. Save panel

## Troubleshooting

### Metrics Not Showing

- Verify API is running: `curl http://localhost:8000/metrics`
- Check Prometheus is scraping: Prometheus UI → Status → Targets
- Verify data source in Grafana: Configuration → Data Sources

### Dashboard Empty

- Check time range (top right of Grafana)
- Verify Prometheus has data: Prometheus UI → Graph
- Check panel queries match metric names

## Next Steps

- Add GPU utilization metrics (if available)
- Add custom alerts
- Create additional dashboards for specific use cases

---

*Grafana dashboards created: November 2024*

