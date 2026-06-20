from app.db.repository import HotspotRepository
from app.services.hotspot_service import HotspotService

# Singleton instantiation
hotspot_repository = HotspotRepository()

def get_hotspot_service() -> HotspotService:
    """Injects the repository into the service layer."""
    return HotspotService(repository=hotspot_repository)