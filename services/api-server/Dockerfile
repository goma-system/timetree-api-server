FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    && rm -rf /var/lib/apt/lists/*

# Copy entire project context for proper package installation
COPY . /app/project/

# Install service-specific dependencies (includes common package)
WORKDIR /app/project/services/api-server
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code to working directory
WORKDIR /app
COPY services/api-server/app/ ./app/

EXPOSE 8000

# Run as non-root user for security
RUN useradd -m -u 1000 apiuser && chown -R apiuser:apiuser /app
USER apiuser

CMD ["python", "-m", "app.main"]