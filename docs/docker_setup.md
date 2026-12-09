# Docker Setup Guide

## Quick Start

### Build and Run

```bash
# Build the image
docker build -t llm-inference-api .

# Run the container
docker run -p 8000:8000 \
  -e MODEL_NAME=facebook/opt-350m \
  -e QUANTIZE=int8 \
  llm-inference-api
```

### Using Docker Compose

```bash
# Start API only
docker-compose up -d

# Start with Redis (for caching)
docker-compose --profile with-redis up -d

# Start with Redis + Prometheus (for monitoring)
docker-compose --profile with-redis --profile with-monitoring up -d

# View logs
docker-compose logs -f api

# Stop
docker-compose down
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `MODEL_NAME` | `facebook/opt-350m` | HuggingFace model to load |
| `QUANTIZE` | `none` | `int8` for dynamic INT8 quantization on CPU |
| `SEMANTIC_CACHE_THRESHOLD` | (none) | cosine threshold, e.g. `0.9`; unset disables the cache |

## Testing

### Health Check
```bash
curl http://localhost:8000/health
```

### Generate Text
```bash
curl -X POST http://localhost:8000/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Hello, how are you?", "max_new_tokens": 64}'
```

### Get Metrics
```bash
curl http://localhost:8000/metrics
```

### Get Dashboard Data
```bash
curl http://localhost:8000/dashboard
```

## GPU Support

### For GPU Support (NVIDIA)

1. **Install NVIDIA Container Toolkit**:
   ```bash
   # Ubuntu/Debian
   distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
   curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
   curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | sudo tee /etc/apt/sources.list.d/nvidia-docker.list
   sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit
   sudo systemctl restart docker
   ```

2. **Run with GPU**:
   ```bash
   docker run --gpus all -p 8000:8000 \
     -e MODEL_NAME=facebook/opt-1.3b \
     llm-inference-api
   ```

3. **Docker Compose with GPU**:
   Add to `docker-compose.yml`:
   ```yaml
   deploy:
     resources:
       reservations:
         devices:
           - driver: nvidia
             count: 1
             capabilities: [gpu]
   ```

## Troubleshooting

### Container Won't Start
- Check logs: `docker logs llm-inference-api`
- Verify port 8000 is not in use
- Check environment variables

### Models Not Loading
- Verify `MODEL_NAME` is correct
- Check internet connection (for downloading models)
- Mount HuggingFace cache: `-v ~/.cache/huggingface:/home/appuser/.cache/huggingface`

### Metrics Not Working
- Verify `/metrics` endpoint: `curl http://localhost:8000/metrics`
- Check Prometheus configuration if using monitoring profile

## Production Considerations

1. **Resource Limits**: Add to `docker-compose.yml`:
   ```yaml
   deploy:
     resources:
       limits:
         cpus: '2'
         memory: 4G
   ```

2. **Security**: 
   - Use non-root user (already in Dockerfile)
   - Don't expose unnecessary ports
   - Use secrets for sensitive data

3. **Monitoring**:
   - Enable Prometheus profile
   - Set up Grafana dashboards
   - Configure alerts

---

*Docker setup created: November 2024*

