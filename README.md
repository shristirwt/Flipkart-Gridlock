# 🚀 Getting Started
## Prerequisites
Make sure you have Docker and Docker Compose installed on your system.

### 1. Run using Docker (Recommended)
The easiest way to get the entire stack (API + Frontend) up and running is using Docker Compose.

```
# Clone the repository
git clone [https://github.com/shristirwt/flipkart-gridlock.git](https://github.com/shristirwt/flipkart-gridlock.git)
cd flipkart-gridlock

# Build and start the containers
docker-compose up --build
```

* The FastAPI Backend will be available at: `http://localhost:8000`
* The Interactive API Docs (Swagger UI) will be at: `http://localhost:8000/docs`
* The Streamlit Dashboard will be available at: `http://localhost:8501`

### 2. Run Locally (Without Docker)
If you prefer to run the services directly on your host machine:
Backend Setup:

```
# Create a virtual environment and activate it
python -m venv venv
source venv/bin/activate  # On Windows use `venv\\Scripts\\activate`

# Install backend requirements
pip install -r requirements.txt

# Run the FastAPI server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Frontend Setup (in a new terminal):
```
cd frontend

# Install frontend requirements
pip install -r requirements-ui.txt

# Run the Streamlit app
streamlit run app.py
```

## 📡 API Endpoints
The FastAPI backend exposes the following key endpoints:

`GET /api/v1/forecast`: Retrieve traffic forecast data.
`GET /api/v1/hotspots`: Fetch active traffic hotspots and contextual scores.

Check out the interactive Swagger documentation at `/docs` for detailed request/response schemas after starting the server.

## 🔬 Data Pipeline & ML
The data engine is located in the `code/` directory. It processes raw data, calculates contextual scores (`2_contextual_scoring.p`y), and enriches the zone data (`3_enrich_zone_scores.py`). The ML model is an XGBoost regressor/classifier serialized in `ml/models/xgboost_traffic.pkl`, which handles the heavy lifting for predictive insights.
