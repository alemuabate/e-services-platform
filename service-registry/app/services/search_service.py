import logging
import httpx
from app.core.config import settings

logger = logging.getLogger(__name__)


class SearchService:
    """
    Lightweight, async Elasticsearch client wrapper using httpx.
    """

    def __init__(self):
        self.client = httpx.AsyncClient(
            base_url=settings.ELASTICSEARCH_URL,
            timeout=5.0
        )
        self.index = settings.REGISTRY_ES_INDEX

    async def initialize_index(self):
        """Create the search index with proper text analysis mappings if it doesn't exist."""
        try:
            # Check if index exists
            resp = await self.client.get(f"/{self.index}")
            if resp.status_code == 200:
                logger.info("Elasticsearch index '%s' already exists.", self.index)
                return

            # Index does not exist, create it
            mapping = {
                "mappings": {
                    "properties": {
                        "name": {"type": "text", "analyzer": "english"},
                        "description": {"type": "text", "analyzer": "english"},
                        "category_name": {"type": "keyword"},
                        "code": {"type": "keyword"},
                        "is_active": {"type": "boolean"}
                    }
                }
            }
            create_resp = await self.client.put(f"/{self.index}", json=mapping)
            create_resp.raise_for_status()
            logger.info("Created Elasticsearch index '%s'.", self.index)
        except Exception as e:
            logger.error("Failed to initialize Elasticsearch index: %s", e)

    async def index_service(self, service_id: str, doc: dict):
        """Add or update a service document in the search index."""
        try:
            url = f"/{self.index}/_doc/{service_id}"
            resp = await self.client.put(url, json=doc)
            resp.raise_for_status()
            logger.debug("Indexed service '%s' in Elasticsearch.", service_id)
        except Exception as e:
            logger.error("Elasticsearch indexing failed for service %s: %s", service_id, e)

    async def delete_service(self, service_id: str):
        """Delete a service from the search index."""
        try:
            url = f"/{self.index}/_doc/{service_id}"
            resp = await self.client.delete(url)
            # 404 is acceptable if it was already deleted
            if resp.status_code != 404:
                resp.raise_for_status()
            logger.debug("Deleted service '%s' from Elasticsearch.", service_id)
        except Exception as e:
            logger.error("Elasticsearch deletion failed for service %s: %s", service_id, e)

    async def search_services(self, search_query: str) -> list[str]:
        """
        Perform a full-text search against description and name.
        Returns a list of matching service UUID strings.
        """
        try:
            url = f"/{self.index}/_search"
            payload = {
                "query": {
                    "bool": {
                        "must": [
                            {
                                "multi_match": {
                                    "query": search_query,
                                    "fields": ["name^2", "description"],
                                    "fuzziness": "AUTO"
                                }
                            }
                        ],
                        "filter": [
                            {"term": {"is_active": True}}
                        ]
                    }
                },
                "_source": False  # Only return document IDs
            }
            resp = await self.client.post(url, json=payload)
            resp.raise_for_status()
            
            hits = resp.json().get("hits", {}).get("hits", [])
            return [hit["_id"] for hit in hits]
        except Exception as e:
            logger.error("Elasticsearch search query failed: %s", e)
            return []

    async def close(self):
        await self.client.aclose()


search_service = SearchService()
