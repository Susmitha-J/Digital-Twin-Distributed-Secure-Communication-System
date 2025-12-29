# iam_service/Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system deps for building some Python packages cleanly
RUN apt-get update && apt-get install -y build-essential && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the IAM service code
COPY . .

# Expose Flask port
EXPOSE 5001

# Run the IAM app
CMD ["python", "app.py"]
