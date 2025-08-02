FROM python:3.11-slim

WORKDIR /app

# Install system dependencies for privileged operations
RUN apt-get update && apt-get install -y \
    sudo \
    samba-common-bin \
    attr \
    && rm -rf /var/lib/apt/lists/*

# Copy entire project context for proper package installation
COPY . /app/project/

# Install service-specific dependencies (includes common package)
WORKDIR /app/project/services/cli-executor
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code to working directory
WORKDIR /app
COPY services/cli-executor/main.py .
COPY services/cli-executor/cli_operations.py .

EXPOSE 8001

# This container runs as root for privileged operations
CMD ["python", "main.py"]