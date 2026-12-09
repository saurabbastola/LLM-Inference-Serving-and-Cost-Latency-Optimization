# Kubernetes Deployment Guide

## Overview

Kubernetes manifests for deploying the LLM Inference Optimization Platform API.

## Files

- `deployment.yaml` - Main deployment configuration
- `service.yaml` - Service definitions (ClusterIP and LoadBalancer)
- `hpa.yaml` - Horizontal Pod Autoscaler configuration

## Quick Start

### Prerequisites

- Kubernetes cluster running (minikube, kind, or cloud provider)
- `kubectl` configured to access your cluster
- Docker image built and available (or pushed to registry)

### Deploy

```bash
# Apply all manifests
kubectl apply -f kubernetes/

# Or apply individually
kubectl apply -f kubernetes/deployment.yaml
kubectl apply -f kubernetes/service.yaml
kubectl apply -f kubernetes/hpa.yaml
```

### Verify Deployment

```bash
# Check deployment status
kubectl get deployments

# Check pods
kubectl get pods -l app=llm-inference-api

# Check services
kubectl get services

# Check HPA
kubectl get hpa
```

### Access the API

```bash
# Port forward to local machine
kubectl port-forward service/llm-inference-api 8000:80

# Test
curl http://localhost:8000/health
```

## Configuration

### Environment Variables

Edit `deployment.yaml` to change:

- `MODEL_NAME`: HuggingFace model to load (keep FP32 size under the memory limit)
- `QUANTIZE`: `none` or `int8`
- `SEMANTIC_CACHE_THRESHOLD`: cosine threshold for the semantic cache, empty to disable

### Resource Limits

Adjust in `deployment.yaml`:

```yaml
resources:
  requests:
    memory: "2Gi"
    cpu: "1000m"
  limits:
    memory: "4Gi"
    cpu: "2000m"
```

### Scaling

Edit `hpa.yaml` to adjust:

- `minReplicas`: Minimum number of pods
- `maxReplicas`: Maximum number of pods
- `averageUtilization`: Target CPU/memory usage

## GPU Support

### For GPU Nodes

Add to `deployment.yaml`:

```yaml
spec:
  template:
    spec:
      containers:
      - name: api
        resources:
          limits:
            nvidia.com/gpu: 1
```

### Node Selector

Add to select GPU nodes:

```yaml
spec:
  template:
    spec:
      nodeSelector:
        accelerator: nvidia-tesla-v100
```

## Monitoring

### Prometheus Integration

If using Prometheus Operator:

```yaml
apiVersion: v1
kind: ServiceMonitor
metadata:
  name: llm-inference-api
spec:
  selector:
    matchLabels:
      app: llm-inference-api
  endpoints:
  - port: http
    path: /metrics
```

## Troubleshooting

### Pods Not Starting

```bash
# Check pod logs
kubectl logs -l app=llm-inference-api

# Check pod events
kubectl describe pod <pod-name>
```

### Service Not Accessible

```bash
# Check service endpoints
kubectl get endpoints llm-inference-api

# Check service details
kubectl describe service llm-inference-api
```

### HPA Not Scaling

```bash
# Check HPA status
kubectl describe hpa llm-inference-api-hpa

# Check metrics server
kubectl top pods
```

## Production Considerations

1. **Use Image Registry**: Push image to registry (Docker Hub, ECR, GCR)
2. **Secrets**: Use Kubernetes secrets for sensitive data
3. **ConfigMaps**: Use ConfigMaps for configuration
4. **Persistent Volumes**: Use PVCs for model cache
5. **Network Policies**: Restrict network access
6. **RBAC**: Set up proper permissions

---

*Kubernetes manifests created: November 2024*

