# Use Python 3.12 slim for a small image and reliable pre-built wheels
FROM python:3.12-slim

# Set environment variables to prevent Python from writing .pyc files
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

# Install dependencies first (this layer gets cached, making builds faster)
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock

# Copy the rest of the project files
COPY . .

# The default command when someone runs `docker run`
# We will use the benchmark script so they instantly see the output
CMD ["python", "-m", "yubi_audit.benchmark"]