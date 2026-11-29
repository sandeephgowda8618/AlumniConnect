"""Integration checks that require the real Redis and Neo4j CI services."""

from uuid import uuid4

from app.core.graph_client import graph_client
from app.core.redis_client import redis_client


def test_redis_is_live_and_round_trips_values():
    assert redis_client.is_live_redis, "Redis must be live; in-memory fallback is not CI coverage"

    key = redis_client.build_key("test", "connectivity", uuid4().hex)
    try:
        assert redis_client.set(key, "connected", ex=30)
        assert redis_client.get(key) == "connected"
    finally:
        redis_client.delete(key)


def test_neo4j_is_live_and_executes_a_query():
    assert graph_client.is_live, "Neo4j must be live; in-memory graph fallback is not CI coverage"
    assert graph_client.execute_query("RETURN 1 AS result") == [{"result": 1}]

    base_id = uuid4().int % 1_000_000_000
    student_id, mentor_id = base_id, base_id + 1
    department_id, skill_id, domain_id = base_id + 2, base_id + 3, base_id + 4
    graph = graph_client.engine

    graph.upsert_department(department_id, "CI Graph Department", "CI")
    graph.upsert_user(student_id, "CI Graph Student", "ACTIVE")
    graph.upsert_user(mentor_id, "CI Graph Mentor", "ACTIVE")
    graph.upsert_student(student_id, student_id, department_id, "CI", 2027)
    graph.upsert_mentor(mentor_id, mentor_id, department_id, job_title="CI Mentor")
    graph.upsert_skill(skill_id, "CI Graph Skill")
    graph.set_student_skill(student_id, skill_id, "ADVANCED", 2)
    graph.set_mentor_skill(mentor_id, skill_id, "EXPERT", 5)
    graph.upsert_domain(domain_id, "CI Graph Domain")
    graph.set_student_domain_interest(student_id, domain_id, 1)
    graph.set_mentor_domain_expertise(mentor_id, domain_id, "EXPERT", True)

    assert graph_client.is_live, "Neo4j graph writes must reach the live database"
    assert any(
        candidate["mentor_id"] == mentor_id
        for candidate in graph.find_shared_skill_candidates(student_id)
    )
    assert any(
        candidate["mentor_id"] == mentor_id
        for candidate in graph.find_domain_aligned_candidates(student_id)
    )
    assert mentor_id in graph.find_alumni_from_same_department(student_id)
    assert graph_client.is_live, "Neo4j graph reads must not fall back to in-memory data"
