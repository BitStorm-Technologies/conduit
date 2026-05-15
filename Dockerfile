FROM python:3.12-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install uv
RUN pip install uv

# Create non-root user
RUN useradd -m -u 1000 bridgeuser && \
    mkdir -p /app && \
    chown -R bridgeuser:bridgeuser /app

# Set working directory
WORKDIR /app

# Copy project files
COPY --chown=bridgeuser:bridgeuser pyproject.toml README.md ./
COPY --chown=bridgeuser:bridgeuser src/ ./src/

# Install dependencies
RUN uv sync --no-dev

# Switch to non-root user
USER bridgeuser

# Expose port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/health/live || exit 1

# Run the application
CMD ["uv", "run", "uvicorn", "bridge.main:app", "--host", "0.0.0.0", "--port", "8080"]