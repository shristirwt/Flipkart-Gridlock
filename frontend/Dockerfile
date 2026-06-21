# Use an official lightweight Python image
FROM python:3.10-slim

# Set the working directory inside the container
WORKDIR /app

# Copy the UI-specific requirements and install them
# (Create a requirements-ui.txt in the frontend folder with streamlit, pydeck, pandas, requests)
COPY requirements-ui.txt .
RUN pip install --no-cache-dir -r requirements-ui.txt

# Copy all the frontend code (app.py, visuals.py, config.py, api_client.py)
COPY . .

# Expose the port Streamlit uses
EXPOSE 8501

# Healthcheck to ensure the container doesn't silently fail
HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health || exit 1

# Command to run the Streamlit app
CMD ["streamlit", "run", "app.py", "--server.port", "8501", "--server.address", "0.0.0.0"]