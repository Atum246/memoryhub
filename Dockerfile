FROM python:3.11-slim

WORKDIR /app

# Install system deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy and install Python deps
COPY pyproject.toml README.md ./
COPY memoryhub/ memoryhub/

RUN pip install --no-cache-dir -e ".[all]"

# Create data directory
RUN mkdir -p /app/data

# Expose port
EXPOSE 7860

# Health check
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD python -c "import httpx; httpx.get('http://localhost:7860/health').raise_for_status()"

# Run server
CMD ["memoryhub", "serve", "--host", "0.0.0.0", "--port", "7860"]
