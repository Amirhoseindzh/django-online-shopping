# Base Python image
FROM python:3.12-slim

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


# Install pipenv
RUN pip install --no-cache-dir pipenv
    
# Copy Pipenv files
COPY Pipfile Pipfile.lock /app/
    

# Create a project-local virtual environment
ENV PIPENV_VENV_IN_PROJECT=1
RUN pipenv install --dev --system


# Copy the full Django project (including manage.py)
COPY . /app

# Copy the entrypoint script
COPY ./docker/entrypoint.sh /entrypoint.sh

# Copy wait-for-it script
COPY ./docker/wait-for-it.sh /wait-for-it.sh

# Convert line endings and set executable permissions for scripts
RUN dos2unix /entrypoint.sh /wait-for-it.sh && \
    chmod +x /entrypoint.sh /wait-for-it.sh

# Set the entrypoint script
ENTRYPOINT ["/entrypoint.sh"]

# Expose port (Django default)
EXPOSE 8000

# Default command
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
