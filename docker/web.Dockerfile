# Base Python image
FROM python:3.12-slim AS builder

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Set working directory inside the container
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    dos2unix \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy Pipenv files
COPY Pipfile Pipfile.lock /app/

# Install pipenv
RUN pip install --upgrade pip setuptools wheel && \
    pip install --no-cache-dir pipenv && \
    pipenv install --deploy --system --ignore-pipfile --dev
    
    

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Copy only necessary system packages (small image)
RUN apt-get update && apt-get install -y --no-install-recommends \
    dos2unix \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy installed Python packages from builder
COPY --from=builder /usr/local/lib/python3.12 /usr/local/lib/python3.12
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy app code
COPY . .

# Copy scripts
COPY ./docker/entrypoint.sh /entrypoint.sh
COPY ./docker/wait-for-it.sh /wait-for-it.sh

# Normalize line endings and permissions
RUN dos2unix /entrypoint.sh /wait-for-it.sh && \
    chmod +x /entrypoint.sh /wait-for-it.sh

EXPOSE 8000

ENTRYPOINT ["/entrypoint.sh"]
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]