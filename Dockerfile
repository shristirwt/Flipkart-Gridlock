# Use an official lightweight Python image
FROM python:3.10-slim

# Set the working directory inside the container
WORKDIR /workspace

# Install system dependencies (required by some libraries like OSMnx or Pandas)
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy the requirements file and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the core API code
COPY app/ ./app/

# Copy the precomputed datasets required by the repository
COPY dataset/ ./dataset/

# Copy the machine learning models required for forecasting
COPY ml/ ./ml/

# Expose the port FastAPI runs on
EXPOSE 8000

# Command to run the production server
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]