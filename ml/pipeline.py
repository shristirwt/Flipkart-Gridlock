import os
import json
import joblib
import logging
import pandas as pd
import numpy as np
import xgboost as xgb
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, Tuple
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score

logging.basicConfig(level=logging.INFO, format='%(asctime)s - [%(levelname)s] - %(message)s')
logger = logging.getLogger("PredictiveIntelligence")

BASE_DIR = Path(__file__).resolve().parents[1]
DATASET_DIR = BASE_DIR / "dataset"
MODEL_DIR = BASE_DIR / "ml" / "models"

class TrafficFeatureEngineer:
    """Handles temporal and lag feature creation for time-series forecasting."""
    
    @staticmethod
    def generate_features(df: pd.DataFrame, is_training: bool = True) -> pd.DataFrame:
        logger.info("Generating temporal and lag features...")
        df = df.copy()
        
        # Simulate a date column if one doesn't exist (for hackathon/dataset compatibility)
        if 'date' not in df.columns:
            df['date'] = pd.to_datetime(datetime.today().date())
            
        df['date'] = pd.to_datetime(df['date'])
        df['day_of_week'] = df['date'].dt.dayofweek
        df['is_weekend'] = df['day_of_week'].isin([5, 6]).astype(int)
        
        # Map time bins to ordinal values for the model
        time_map = {"Morning Rush": 0, "Midday": 1, "Evening Rush": 2, "Night": 3}
        df['time_bin_encoded'] = df['time_bin'].map(time_map).fillna(-1)

        # Historical Lag Features (Assuming historical data is passed)
        df = df.sort_values(by=['dynamic_zone_id', 'time_bin', 'date'])
        df['score_lag_1d'] = df.groupby(['dynamic_zone_id', 'time_bin'])['choke_score'].shift(1).fillna(df['choke_score'])
        df['score_roll_avg_3d'] = df.groupby(['dynamic_zone_id', 'time_bin'])['choke_score'].transform(lambda x: x.rolling(3, min_periods=1).mean())
        
        if is_training:
            # Target is the next day's score
            df['target_score'] = df.groupby(['dynamic_zone_id', 'time_bin'])['choke_score'].shift(-1)
            df = df.dropna(subset=['target_score'])
            
        return df

class ChokeScorePredictor:
    """XGBoost Regressor pipeline."""
    
    def __init__(self):
        self.model = xgb.XGBRegressor(
            n_estimators=100,
            learning_rate=0.1,
            max_depth=5,
            objective='reg:squarederror',
            random_state=42
        )
        self.features = ['day_of_week', 'is_weekend', 'time_bin_encoded', 
                         'road_capacity_constraint', 'score_lag_1d', 'score_roll_avg_3d']

    def train(self, df: pd.DataFrame) -> Dict[str, float]:
        logger.info("Training XGBoost Regressor...")
        X = df[self.features]
        y = df['target_score']
        
        self.model.fit(X, y)
        
        preds = self.model.predict(X)
        metrics = {
            "RMSE": float(np.sqrt(mean_squared_error(y, preds))),
            "MAE": float(mean_absolute_error(y, preds)),
            "R2": float(r2_score(y, preds))
        }
        logger.info(f"Training Metrics: {metrics}")
        return metrics

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        X = df[self.features]
        preds = self.model.predict(X)
        return np.clip(preds, 0.0, 100.0) # Strictly bound between 0-100

    def get_feature_importance(self) -> Dict[str, float]:
        importance = self.model.feature_importances_
        return {feat: float(imp) for feat, imp in zip(self.features, importance)}

class BatchInferenceEngine:
    """Generates tomorrow's forecast and saves to JSON for FastAPI."""
    
    @staticmethod
    def classify_risk(score: float) -> str:
        if score >= 80: return "Critical"
        if score >= 60: return "High"
        if score >= 40: return "Moderate"
        return "Low"

    def run_inference(self, df: pd.DataFrame, model: ChokeScorePredictor, output_path: str):
        logger.info("Running batch inference for tomorrow's forecast...")
        forecast_df = df.copy()
        
        forecast_df['predicted_choke_score'] = model.predict(forecast_df).round(1)
        forecast_df['predicted_risk_level'] = forecast_df['predicted_choke_score'].apply(self.classify_risk)
        
        # Keep necessary API columns
        cols = ['dynamic_zone_id', 'time_bin', 'center_latitude', 'center_longitude', 
                'predicted_choke_score', 'predicted_risk_level', 'road_capacity_constraint']
        output = forecast_df[cols].to_dict(orient='records')
        
        with open(output_path, 'w') as f:
            json.dump(output, f, indent=2)
        logger.info(f"Forecast saved to {output_path}")

if __name__ == "__main__":
    # Simulate the offline nightly cron job
    df_historical = pd.read_json(DATASET_DIR / "dynamic_zone_scores.json")
    
    # 1. Feature Engineering
    engineer = TrafficFeatureEngineer()
    df_train = engineer.generate_features(df_historical, is_training=True)
    df_infer = engineer.generate_features(df_historical, is_training=False)
    
    # 2. Train Model
    predictor = ChokeScorePredictor()
    # (Fallback logic if dataset is too small to split dates in hackathon mode)
    if df_train.empty: df_train = df_infer.copy(); df_train['target_score'] = df_train['choke_score'] * np.random.uniform(0.9, 1.1, len(df_train))
    
    metrics = predictor.train(df_train)
    
    # 3. Save Artifacts
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(predictor.model, MODEL_DIR / "xgboost_traffic.pkl")
    with open(MODEL_DIR / "feature_importance.json", "w") as f:
        json.dump(predictor.get_feature_importance(), f)
        
    # 4. Generate Tomorrow's Forecast
    inference = BatchInferenceEngine()
    inference.run_inference(df_infer, predictor, DATASET_DIR / "forecast_scores.json")
