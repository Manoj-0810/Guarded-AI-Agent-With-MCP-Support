FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy backend requirements first
COPY agent-backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy agent-backend and vault-mcp to /app
COPY agent-backend /app/agent-backend
COPY vault-mcp /app/vault-mcp

# Expose port
EXPOSE 8000

# Create sandbox directory
RUN mkdir -p /vault/sandbox

# Set working directory to agent-backend
WORKDIR /app/agent-backend

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
