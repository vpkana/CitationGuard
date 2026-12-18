# Base image
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Configure Python environment
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Copy and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code
COPY . .

# Expose application port
EXPOSE 8765

# Start the application
CMD ["python", "server.py", "--host", "0.0.0.0", "--port", "8765", "--no-browser"]