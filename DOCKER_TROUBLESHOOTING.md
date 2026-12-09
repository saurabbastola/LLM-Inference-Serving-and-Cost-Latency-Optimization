# Docker Troubleshooting Guide

## Common Issues

### Issue 1: Docker Desktop Not Running (Windows)

**Error**: `error during connect: Head "http://%2F%2F.%2Fpipe%2FdockerDesktopLinuxEngine/_ping"`

**Solution**:
1. **Start Docker Desktop**:
   - Open Docker Desktop application
   - Wait for it to fully start (whale icon in system tray should be steady)
   - Check system tray for Docker icon

2. **Verify Docker is running**:
   ```bash
   docker --version
   docker ps
   ```

3. **If Docker Desktop is not installed**:
   - Download from: https://www.docker.com/products/docker-desktop
   - Install and restart your computer
   - Start Docker Desktop

---

### Issue 2: Docker Build Fails

**Common causes**:
- Network issues (can't download base images)
- Insufficient disk space
- Docker daemon not running

**Solutions**:
```bash
# Check Docker status
docker info

# Check disk space
docker system df

# Clean up if needed
docker system prune
```

---

### Issue 3: Port Already in Use

**Error**: `port is already allocated`

**Solution**:
```bash
# Find what's using port 8000
netstat -ano | findstr :8000  # Windows
# or
lsof -i :8000  # Linux/Mac

# Use different port in docker-compose.yml
ports:
  - "8001:8000"  # Change 8001 to any available port
```

---

### Issue 4: Permission Denied (Linux/Mac)

**Error**: `permission denied while trying to connect to the Docker daemon socket`

**Solution**:
```bash
# Add user to docker group (Linux)
sudo usermod -aG docker $USER
# Log out and back in

# Or use sudo (not recommended for production)
sudo docker build -t llm-inference-api .
```

---

## Alternative: Skip Docker for Now

If you don't want to set up Docker right now, you can:

1. **Continue with local development** (API works without Docker)
2. **Skip to Kubernetes manifests** (can deploy without Docker locally)
3. **Test API directly** (already working from previous steps)

---

*Troubleshooting guide created: November 2024*

