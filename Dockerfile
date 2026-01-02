# Use official Python image
FROM python:3.12-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && \
    apt-get install -y build-essential wget sqlite3 libsqlite3-dev flac && \
    rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt ./
RUN pip install --default-timeout=600 --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

# Expose port for the application
EXPOSE 8000

# Set environment variables
ENV PYTHONUNBUFFERED=1
# ENV CHAINLIT_DISABLE_WELCOME_EMAIL=true

# Default command
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
# CMD ["chainlit", "run", "./app.py", "--headless", "--host", "0.0.0.0", "--port", "8000"]