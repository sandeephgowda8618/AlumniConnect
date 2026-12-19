"""AlumniConnect Cache Service
Implements Redis Design Specification §4 (Read Caches), §7 (TTL Policies),
and §9 (Targeted Cache Invalidation).
"""

import json
import hashlib
from typing import Optional, Dict, Any, List
from app.core.redis_client import redis_client


class CacheService:
    @staticmethod
    def get_public_mentor_profile(mentor_id: int) -> Optional[Dict[str, Any]]:
        key = redis_client.build_key("mentor", "profile", mentor_id, "public")
        cached = redis_client.get(key)
        if cached:
            try:
                return json.loads(cached)
            except Exception:
                return None
        return None

    @staticmethod
    def set_public_mentor_profile(mentor_id: int, profile_data: Dict[str, Any], ttl: int = 600):
        key = redis_client.build_key("mentor", "profile", mentor_id, "public")
        redis_client.set(key, json.dumps(profile_data, default=str), ex=ttl)

    @staticmethod
    def invalidate_mentor_profile(mentor_id: int):
        pattern = redis_client.build_key("mentor", "profile", mentor_id, "*")
        redis_client.delete_by_pattern(pattern)

    @staticmethod
    def get_skills_catalog() -> Optional[List[Dict[str, Any]]]:
        key = redis_client.build_key("catalog", "skills", "all")
        cached = redis_client.get(key)
        if cached:
            try:
                return json.loads(cached)
            except Exception:
                return None
        return None

    @staticmethod
    def set_skills_catalog(skills: List[Dict[str, Any]], ttl: int = 3600):
        key = redis_client.build_key("catalog", "skills", "all")
        redis_client.set(key, json.dumps(skills), ex=ttl)

    @staticmethod
    def get_domains_catalog() -> Optional[List[Dict[str, Any]]]:
        key = redis_client.build_key("catalog", "domains", "all")
        cached = redis_client.get(key)
        if cached:
            try:
                return json.loads(cached)
            except Exception:
                return None
        return None

    @staticmethod
    def set_domains_catalog(domains: List[Dict[str, Any]], ttl: int = 3600):
        key = redis_client.build_key("catalog", "domains", "all")
        redis_client.set(key, json.dumps(domains), ex=ttl)

    @staticmethod
    def invalidate_catalogues():
        for resource in ("skills", "domains"):
            redis_client.delete(redis_client.build_key("catalog", resource, "all"))

    # Redis design 5: rec:student:{id}:filters:{digest}:g{epoch}. Advancing the epoch makes
    # every older list unreachable, including one still being computed from older data.

    @staticmethod
    def recommendation_epoch() -> str:
        return redis_client.get(redis_client.build_key("version", "recommendations", "all")) or "0"

    @staticmethod
    def recommendation_key(student_id: int, filters: Dict[str, Any], limit: int, epoch: str) -> str:
        content = json.dumps({"filters": filters, "limit": limit}, sort_keys=True)
        digest = hashlib.md5(content.encode(), usedforsecurity=False).hexdigest()[:16]
        return redis_client.build_key(
            "rec", f"student:{student_id}", f"filters:{digest}", f"g{epoch}"
        )

    @staticmethod
    def get_recommendations(key: str) -> Optional[List[Dict[str, Any]]]:
        cached = redis_client.get(key)
        return json.loads(cached) if cached else None

    @staticmethod
    def set_recommendations(key: str, results: List[Dict[str, Any]], ttl: int = 300):
        redis_client.set(key, json.dumps(results, default=str), ex=ttl)

    @staticmethod
    def invalidate_student_recommendations(student_id: int):
        redis_client.delete_by_pattern(redis_client.build_key("rec", f"student:{student_id}", "*"))

    @staticmethod
    def invalidate_all_recommendations():
        """Mentor eligibility, skills, domains and ratings affect every student's lists."""
        redis_client.increment(redis_client.build_key("version", "recommendations", "all"))
