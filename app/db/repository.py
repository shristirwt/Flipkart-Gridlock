import json
import logging
from typing import List, Dict, Optional

logger = logging.getLogger("API_Repository")

class HotspotRepository:
    """Memory-resident data store for precomputed Phase 1 & 2 outputs."""
    
    def __init__(self):
        self._data: List[Dict] = []
        
    def load_data(self, filepath: str):
        """Loads precomputed dynamic zone scores into memory."""
        try:
            with open(filepath, 'r') as f:
                self._data = json.load(f)
            logger.info(f"Successfully loaded {len(self._data)} dynamic zones into memory.")
        except FileNotFoundError:
            logger.error(f"Dataset not found at {filepath}. Ensure Phase 2 is complete.")
            self._data = []

    def get_all(self) -> List[Dict]:
        return self._data

    def get_by_zone_and_time(self, zone_id: str, time_bin: str) -> Optional[Dict]:
        """O(N) search. Can be optimized to O(1) with a hash map if dataset grows heavily."""
        for record in self._data:
            # Matches exact dynamic_zone_id OR base zone name + time_bin
            if (record.get("dynamic_zone_id") == zone_id or zone_id in record.get("dynamic_zone_id", "")) \
               and record.get("time_bin") == time_bin:
                return record
        return None

    def update_feedback(self, zone_id: str, time_bin: str, status: str, notes: Optional[str] = None) -> Optional[Dict]:
        record = self.get_by_zone_and_time(zone_id, time_bin)
        if not record:
            return None
        record["feedback_status"] = status
        record["feedback_notes"] = notes
        return record
