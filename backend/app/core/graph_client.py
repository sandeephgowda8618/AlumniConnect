"""AlumniConnect Neo4j Graph Client & Resilient In-Memory Graph Fallback
Implements the Neo4j Graph Design Specification:
- Node labels: User, Student, Mentor, Skill, Domain, Company, Department
- Edge labels: HAS_STUDENT_PROFILE, HAS_MENTOR_PROFILE, HAS_SKILL, SPECIALIZES_IN,
  INTERESTED_IN, WORKS_AT, BELONGS_TO, MENTORED_BY
Uses official neo4j driver if connected; otherwise falls back to a high-performance NetworkX graph
to guarantee that graph traversal and relationship-based candidate discovery always succeed.
"""

import logging
from typing import Any, Dict, List, Optional
import networkx as nx

from app.core.config import settings

logger = logging.getLogger("alumniconnect.graph")


class InMemoryGraphEngine:
    """NetworkX-powered graph engine mirroring AlumniConnect Neo4j schema & traversals."""

    def __init__(self):
        self.g = nx.DiGraph()

    def clear(self):
        self.g.clear()

    # --- Schema & Upsert Operations ---

    def upsert_user(self, user_id: int, display_name: str, account_status: str):
        node_id = f"User:{user_id}"
        self.g.add_node(
            node_id,
            label="User",
            userId=user_id,
            displayName=display_name,
            accountStatus=account_status,
        )

    def upsert_student(
        self,
        student_id: int,
        user_id: int,
        department_id: int,
        programme: str = "",
        graduation_year: int = 0,
    ):
        s_node = f"Student:{student_id}"
        u_node = f"User:{user_id}"
        dept_node = f"Department:{department_id}"

        self.g.add_node(
            s_node,
            label="Student",
            studentId=student_id,
            userId=user_id,
            programme=programme,
            graduationYear=graduation_year,
        )
        if self.g.has_node(u_node):
            self.g.add_edge(u_node, s_node, type="HAS_STUDENT_PROFILE")
        if self.g.has_node(dept_node):
            self.g.add_edge(s_node, dept_node, type="BELONGS_TO")

    def upsert_mentor(
        self,
        mentor_id: int,
        user_id: int,
        department_id: int,
        company_id: Optional[int] = None,
        job_title: str = "",
        years_experience: float = 0.0,
    ):
        m_node = f"Mentor:{mentor_id}"
        u_node = f"User:{user_id}"
        dept_node = f"Department:{department_id}"

        self.g.add_node(
            m_node,
            label="Mentor",
            mentorId=mentor_id,
            userId=user_id,
            jobTitle=job_title,
            yearsExperience=years_experience,
        )
        if self.g.has_node(u_node):
            self.g.add_edge(u_node, m_node, type="HAS_MENTOR_PROFILE")
        if self.g.has_node(dept_node):
            self.g.add_edge(m_node, dept_node, type="BELONGS_TO")
        if company_id:
            comp_node = f"Company:{company_id}"
            if self.g.has_node(comp_node):
                self.g.add_edge(m_node, comp_node, type="WORKS_AT", jobTitle=job_title)

    def upsert_skill(self, skill_id: int, name: str, category: str = ""):
        node_id = f"Skill:{skill_id}"
        self.g.add_node(node_id, label="Skill", skillId=skill_id, name=name, category=category)

    def upsert_domain(self, domain_id: int, name: str, description: str = ""):
        node_id = f"Domain:{domain_id}"
        self.g.add_node(
            node_id, label="Domain", domainId=domain_id, name=name, description=description
        )

    def upsert_department(self, department_id: int, name: str, code: str = ""):
        node_id = f"Department:{department_id}"
        self.g.add_node(
            node_id, label="Department", departmentId=department_id, name=name, code=code
        )

    def upsert_company(self, company_id: int, name: str, industry: str = ""):
        node_id = f"Company:{company_id}"
        self.g.add_node(
            node_id, label="Company", companyId=company_id, name=name, industry=industry
        )

    def set_student_skill(
        self, student_id: int, skill_id: int, proficiency: str, years: float = 0.0
    ):
        s_node = f"Student:{student_id}"
        sk_node = f"Skill:{skill_id}"
        if self.g.has_node(s_node) and self.g.has_node(sk_node):
            self.g.add_edge(
                s_node, sk_node, type="HAS_SKILL", proficiency=proficiency, yearsExperience=years
            )

    def set_mentor_skill(self, mentor_id: int, skill_id: int, proficiency: str, years: float = 0.0):
        m_node = f"Mentor:{mentor_id}"
        sk_node = f"Skill:{skill_id}"
        if self.g.has_node(m_node) and self.g.has_node(sk_node):
            self.g.add_edge(
                m_node, sk_node, type="HAS_SKILL", proficiency=proficiency, yearsExperience=years
            )

    def set_student_domain_interest(self, student_id: int, domain_id: int, priority: int = 1):
        s_node = f"Student:{student_id}"
        d_node = f"Domain:{domain_id}"
        if self.g.has_node(s_node) and self.g.has_node(d_node):
            self.g.add_edge(s_node, d_node, type="INTERESTED_IN", priorityOrder=priority)

    def set_mentor_domain_expertise(
        self, mentor_id: int, domain_id: int, level: str = "EXPERT", is_primary: bool = False
    ):
        m_node = f"Mentor:{mentor_id}"
        d_node = f"Domain:{domain_id}"
        if self.g.has_node(m_node) and self.g.has_node(d_node):
            self.g.add_edge(
                m_node, d_node, type="SPECIALIZES_IN", expertiseLevel=level, isPrimary=is_primary
            )

    def record_mentored_by(self, student_id: int, mentor_id: int, allocation_id: int):
        s_node = f"Student:{student_id}"
        m_node = f"Mentor:{mentor_id}"
        if self.g.has_node(s_node) and self.g.has_node(m_node):
            self.g.add_edge(s_node, m_node, type="MENTORED_BY", allocationId=allocation_id)

    def remove_student_skill(self, student_id: int, skill_id: int):
        self.g.remove_edge(f"Student:{student_id}", f"Skill:{skill_id}") if self.g.has_edge(
            f"Student:{student_id}", f"Skill:{skill_id}"
        ) else None

    def remove_student_domain_interest(self, student_id: int, domain_id: int):
        self.g.remove_edge(f"Student:{student_id}", f"Domain:{domain_id}") if self.g.has_edge(
            f"Student:{student_id}", f"Domain:{domain_id}"
        ) else None

    def remove_mentor_skill(self, mentor_id: int, skill_id: int):
        self.g.remove_edge(f"Mentor:{mentor_id}", f"Skill:{skill_id}") if self.g.has_edge(
            f"Mentor:{mentor_id}", f"Skill:{skill_id}"
        ) else None

    def remove_mentor_domain_expertise(self, mentor_id: int, domain_id: int):
        self.g.remove_edge(f"Mentor:{mentor_id}", f"Domain:{domain_id}") if self.g.has_edge(
            f"Mentor:{mentor_id}", f"Domain:{domain_id}"
        ) else None

    def clear_student_profile_relationships(self, student_id: int):
        node = f"Student:{student_id}"
        if self.g.has_node(node):
            for _, target, data in list(self.g.out_edges(node, data=True)):
                if data.get("type") in ("HAS_SKILL", "INTERESTED_IN"):
                    self.g.remove_edge(node, target)

    # --- Core Cypher Traversal Equivalents (Neo4j Graph Design §10) ---

    def find_shared_skill_candidates(self, student_id: int) -> List[Dict[str, Any]]:
        """Finds mentors who share one or more skills with the student:
        MATCH (s:Student {studentId: $id})-[:HAS_SKILL]->(k:Skill)<-[:HAS_SKILL]-(m:Mentor)
        """
        s_node = f"Student:{student_id}"
        if not self.g.has_node(s_node):
            return []

        student_skills = set()
        for _, target, data in self.g.out_edges(s_node, data=True):
            if data.get("type") == "HAS_SKILL":
                student_skills.add(target)

        candidates: Dict[int, Dict[str, Any]] = {}
        for m_node in [n for n, d in self.g.nodes(data=True) if d.get("label") == "Mentor"]:
            matched_skills = []
            for _, target, data in self.g.out_edges(m_node, data=True):
                if data.get("type") == "HAS_SKILL" and target in student_skills:
                    skill_name = self.g.nodes[target].get("name", "")
                    matched_skills.append(
                        {
                            "skill_id": self.g.nodes[target].get("skillId"),
                            "skill_name": skill_name,
                            "mentor_proficiency": data.get("proficiency", "INTERMEDIATE"),
                            "mentor_years": data.get("yearsExperience", 0.0),
                        }
                    )
            if matched_skills:
                m_data = self.g.nodes[m_node]
                candidates[m_data["mentorId"]] = {
                    "mentor_id": m_data["mentorId"],
                    "shared_skills": matched_skills,
                    "shared_skill_count": len(matched_skills),
                }
        return list(candidates.values())

    def find_domain_aligned_candidates(self, student_id: int) -> List[Dict[str, Any]]:
        """Finds mentors specialized in domains the student is interested in:
        MATCH (s:Student)-[:INTERESTED_IN]->(d:Domain)<-[:SPECIALIZES_IN]-(m:Mentor)
        """
        s_node = f"Student:{student_id}"
        if not self.g.has_node(s_node):
            return []

        student_domains = {}
        for _, target, data in self.g.out_edges(s_node, data=True):
            if data.get("type") == "INTERESTED_IN":
                student_domains[target] = data.get("priorityOrder", 1)

        candidates: Dict[int, Dict[str, Any]] = {}
        for m_node in [n for n, d in self.g.nodes(data=True) if d.get("label") == "Mentor"]:
            matched_domains = []
            for _, target, data in self.g.out_edges(m_node, data=True):
                if data.get("type") == "SPECIALIZES_IN" and target in student_domains:
                    d_data = self.g.nodes[target]
                    matched_domains.append(
                        {
                            "domain_id": d_data.get("domainId"),
                            "domain_name": d_data.get("name"),
                            "expertise_level": data.get("expertiseLevel", "ADVANCED"),
                            "student_priority": student_domains[target],
                            "is_primary": data.get("isPrimary", False),
                        }
                    )
            if matched_domains:
                m_data = self.g.nodes[m_node]
                candidates[m_data["mentorId"]] = {
                    "mentor_id": m_data["mentorId"],
                    "matched_domains": matched_domains,
                    "matched_domain_count": len(matched_domains),
                }
        return list(candidates.values())

    def find_alumni_from_same_department(self, student_id: int) -> List[int]:
        """MATCH (s:Student)-[:BELONGS_TO]->(d:Department)<-[:BELONGS_TO]-(m:Mentor)"""
        s_node = f"Student:{student_id}"
        if not self.g.has_node(s_node):
            return []

        s_depts = [
            t for _, t, d in self.g.out_edges(s_node, data=True) if d.get("type") == "BELONGS_TO"
        ]
        if not s_depts:
            return []

        dept = s_depts[0]
        mentors = []
        for m_node, _, d in self.g.in_edges(dept, data=True):
            if d.get("type") == "BELONGS_TO" and self.g.nodes[m_node].get("label") == "Mentor":
                mentors.append(self.g.nodes[m_node]["mentorId"])
        return mentors


class GraphManager:
    """Manages Neo4j driver connection with transparent fallback to in-memory graph."""

    def __init__(self):
        self._driver = None
        self._is_live = False
        self.engine = InMemoryGraphEngine()
        self._init_connection()

    def _init_connection(self):
        try:
            from neo4j import GraphDatabase

            driver = GraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
                connection_timeout=1.0,
            )
            driver.verify_connectivity()
            self._driver = driver
            self._is_live = True
            self.engine = Neo4jGraphEngine(self)
            logger.info("Connected successfully to Neo4j database.")
        except Exception as e:
            logger.warning(f"Neo4j unavailable ({e}). Using resilient in-memory graph engine.")
            self._driver = None
            self._is_live = False

    @property
    def is_live(self) -> bool:
        return self._is_live and self._driver is not None

    def execute_query(
        self, query: str, parameters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        rows = self._execute_remote(query, parameters)
        return rows if rows is not None else []

    def _execute_remote(
        self, query: str, parameters: Optional[Dict[str, Any]] = None
    ) -> Optional[List[Dict[str, Any]]]:
        if not self._is_live or self._driver is None:
            return None
        try:
            with self._driver.session() as session:
                result = session.run(query, parameters or {})
                return [record.data() for record in result]
        except Exception as error:
            logger.error("Neo4j query execution failed (%s). Falling back to local graph.", error)
            self._is_live = False
            return None


class Neo4jGraphEngine(InMemoryGraphEngine):
    """Keep a local resilience projection while using Neo4j for live graph reads and writes."""

    APP = "AlumniConnect"

    def __init__(self, manager: GraphManager):
        super().__init__()
        self.manager = manager

    def _write(self, query: str, parameters: Dict[str, Any]) -> None:
        self.manager._execute_remote(query, {**parameters, "app": self.APP})

    def clear(self):
        super().clear()
        self._write("MATCH (n {application: $app}) DETACH DELETE n", {})

    def upsert_user(self, user_id: int, display_name: str, account_status: str):
        super().upsert_user(user_id, display_name, account_status)
        self._write(
            "MERGE (u:User {userId: $id}) SET u.application=$app, u.displayName=$name, u.accountStatus=$status",
            {"id": user_id, "name": display_name, "status": account_status},
        )

    def upsert_department(self, department_id: int, name: str, code: str = ""):
        super().upsert_department(department_id, name, code)
        self._write(
            "MERGE (d:Department {departmentId: $id}) SET d.application=$app, d.name=$name, d.code=$code",
            {"id": department_id, "name": name, "code": code},
        )

    def upsert_company(self, company_id: int, name: str, industry: str = ""):
        super().upsert_company(company_id, name, industry)
        self._write(
            "MERGE (c:Company {companyId: $id}) SET c.application=$app, c.name=$name, c.industry=$industry",
            {"id": company_id, "name": name, "industry": industry},
        )

    def upsert_skill(self, skill_id: int, name: str, category: str = ""):
        super().upsert_skill(skill_id, name, category)
        self._write(
            "MERGE (s:Skill {skillId: $id}) SET s.application=$app, s.name=$name, s.category=$category",
            {"id": skill_id, "name": name, "category": category},
        )

    def upsert_domain(self, domain_id: int, name: str, description: str = ""):
        super().upsert_domain(domain_id, name, description)
        self._write(
            "MERGE (d:Domain {domainId: $id}) SET d.application=$app, d.name=$name, d.description=$description",
            {"id": domain_id, "name": name, "description": description},
        )

    def upsert_student(
        self,
        student_id: int,
        user_id: int,
        department_id: int,
        programme: str = "",
        graduation_year: int = 0,
    ):
        super().upsert_student(student_id, user_id, department_id, programme, graduation_year)
        self._write(
            "MERGE (s:Student {studentId:$id}) SET s.application=$app, s.userId=$user, s.programme=$programme, s.graduationYear=$year "
            "MERGE (u:User {userId:$user}) SET u.application=$app "
            "MERGE (d:Department {departmentId:$department}) SET d.application=$app "
            "MERGE (u)-[:HAS_STUDENT_PROFILE]->(s) MERGE (s)-[:BELONGS_TO]->(d)",
            {
                "id": student_id,
                "user": user_id,
                "department": department_id,
                "programme": programme,
                "year": graduation_year,
            },
        )

    def upsert_mentor(
        self,
        mentor_id: int,
        user_id: int,
        department_id: int,
        company_id: Optional[int] = None,
        job_title: str = "",
        years_experience: float = 0.0,
    ):
        super().upsert_mentor(
            mentor_id, user_id, department_id, company_id, job_title, years_experience
        )
        self._write(
            "MERGE (m:Mentor {mentorId:$id}) SET m.application=$app, m.userId=$user, m.jobTitle=$title, m.yearsExperience=$years "
            "MERGE (u:User {userId:$user}) SET u.application=$app "
            "MERGE (d:Department {departmentId:$department}) SET d.application=$app "
            "MERGE (u)-[:HAS_MENTOR_PROFILE]->(m) MERGE (m)-[:BELONGS_TO]->(d) "
            "WITH m OPTIONAL MATCH (c:Company {companyId:$company}) "
            "FOREACH (_ IN CASE WHEN c IS NULL THEN [] ELSE [1] END | MERGE (m)-[:WORKS_AT]->(c))",
            {
                "id": mentor_id,
                "user": user_id,
                "department": department_id,
                "company": company_id,
                "title": job_title,
                "years": years_experience,
            },
        )

    def set_student_skill(
        self, student_id: int, skill_id: int, proficiency: str, years: float = 0.0
    ):
        super().set_student_skill(student_id, skill_id, proficiency, years)
        self._write(
            "MATCH (s:Student {studentId:$student}), (k:Skill {skillId:$skill}) "
            "WHERE s.application=$app AND k.application=$app "
            "MERGE (s)-[r:HAS_SKILL]->(k) SET r.proficiency=$level, r.yearsExperience=$years",
            {"student": student_id, "skill": skill_id, "level": proficiency, "years": years},
        )

    def set_mentor_skill(self, mentor_id: int, skill_id: int, proficiency: str, years: float = 0.0):
        super().set_mentor_skill(mentor_id, skill_id, proficiency, years)
        self._write(
            "MATCH (m:Mentor {mentorId:$mentor}), (k:Skill {skillId:$skill}) "
            "WHERE m.application=$app AND k.application=$app "
            "MERGE (m)-[r:HAS_SKILL]->(k) SET r.proficiency=$level, r.yearsExperience=$years",
            {"mentor": mentor_id, "skill": skill_id, "level": proficiency, "years": years},
        )

    def set_student_domain_interest(self, student_id: int, domain_id: int, priority: int = 1):
        super().set_student_domain_interest(student_id, domain_id, priority)
        self._write(
            "MATCH (s:Student {studentId:$student}), (d:Domain {domainId:$domain}) "
            "WHERE s.application=$app AND d.application=$app "
            "MERGE (s)-[r:INTERESTED_IN]->(d) SET r.priorityOrder=$priority",
            {"student": student_id, "domain": domain_id, "priority": priority},
        )

    def set_mentor_domain_expertise(
        self, mentor_id: int, domain_id: int, level: str = "EXPERT", is_primary: bool = False
    ):
        super().set_mentor_domain_expertise(mentor_id, domain_id, level, is_primary)
        self._write(
            "MATCH (m:Mentor {mentorId:$mentor}), (d:Domain {domainId:$domain}) "
            "WHERE m.application=$app AND d.application=$app "
            "MERGE (m)-[r:SPECIALIZES_IN]->(d) SET r.expertiseLevel=$level, r.isPrimary=$primary",
            {"mentor": mentor_id, "domain": domain_id, "level": level, "primary": is_primary},
        )

    def record_mentored_by(self, student_id: int, mentor_id: int, allocation_id: int):
        super().record_mentored_by(student_id, mentor_id, allocation_id)
        self._write(
            "MATCH (s:Student {studentId:$student}), (m:Mentor {mentorId:$mentor}) "
            "WHERE s.application=$app AND m.application=$app "
            "MERGE (s)-[r:MENTORED_BY {allocationId:$allocation}]->(m)",
            {"student": student_id, "mentor": mentor_id, "allocation": allocation_id},
        )

    def _remove_edge(self, left: str, right: str, left_id: int, right_id: int, relationship: str):
        left_node, left_key = left.split(":")
        right_node, right_key = right.split(":")
        self.g.remove_edge(left, right) if self.g.has_edge(left, right) else None
        self._write(
            f"MATCH (a:{left_node} {{{left_key}:$left}})-[r:{relationship}]->(b:{right_node} {{{right_key}:$right}}) DELETE r",
            {"left": left_id, "right": right_id},
        )

    def remove_student_skill(self, student_id: int, skill_id: int):
        self._remove_edge(
            f"Student:{student_id}", f"Skill:{skill_id}", student_id, skill_id, "HAS_SKILL"
        )

    def remove_student_domain_interest(self, student_id: int, domain_id: int):
        self._remove_edge(
            f"Student:{student_id}", f"Domain:{domain_id}", student_id, domain_id, "INTERESTED_IN"
        )

    def remove_mentor_skill(self, mentor_id: int, skill_id: int):
        self._remove_edge(
            f"Mentor:{mentor_id}", f"Skill:{skill_id}", mentor_id, skill_id, "HAS_SKILL"
        )

    def remove_mentor_domain_expertise(self, mentor_id: int, domain_id: int):
        self._remove_edge(
            f"Mentor:{mentor_id}", f"Domain:{domain_id}", mentor_id, domain_id, "SPECIALIZES_IN"
        )

    def clear_student_profile_relationships(self, student_id: int):
        node = f"Student:{student_id}"
        if self.g.has_node(node):
            for _, target, data in list(self.g.out_edges(node, data=True)):
                if data.get("type") in ("HAS_SKILL", "INTERESTED_IN"):
                    self.g.remove_edge(node, target)
        self._write(
            "MATCH (s:Student {studentId:$student, application:$app})-[r:HAS_SKILL|INTERESTED_IN]->() DELETE r",
            {"student": student_id},
        )

    def find_shared_skill_candidates(self, student_id: int) -> List[Dict[str, Any]]:
        rows = self.manager._execute_remote(
            "MATCH (s:Student {studentId:$student})-[:HAS_SKILL]->(k:Skill)<-[r:HAS_SKILL]-(m:Mentor) "
            "WHERE s.application=$app AND k.application=$app AND m.application=$app "
            "WITH m, collect({skill_id:k.skillId, skill_name:k.name, mentor_proficiency:r.proficiency, mentor_years:r.yearsExperience}) AS shared_skills "
            "RETURN m.mentorId AS mentor_id, shared_skills, size(shared_skills) AS shared_skill_count",
            {"student": student_id, "app": self.APP},
        )
        return rows if rows is not None else super().find_shared_skill_candidates(student_id)

    def find_domain_aligned_candidates(self, student_id: int) -> List[Dict[str, Any]]:
        rows = self.manager._execute_remote(
            "MATCH (s:Student {studentId:$student})-[i:INTERESTED_IN]->(d:Domain)<-[r:SPECIALIZES_IN]-(m:Mentor) "
            "WHERE s.application=$app AND d.application=$app AND m.application=$app "
            "WITH m, collect({domain_id:d.domainId, domain_name:d.name, expertise_level:r.expertiseLevel, student_priority:i.priorityOrder, is_primary:r.isPrimary}) AS matched_domains "
            "RETURN m.mentorId AS mentor_id, matched_domains, size(matched_domains) AS matched_domain_count",
            {"student": student_id, "app": self.APP},
        )
        return rows if rows is not None else super().find_domain_aligned_candidates(student_id)

    def find_alumni_from_same_department(self, student_id: int) -> List[int]:
        rows = self.manager._execute_remote(
            "MATCH (s:Student {studentId:$student})-[:BELONGS_TO]->(d:Department)<-[:BELONGS_TO]-(m:Mentor) "
            "WHERE s.application=$app AND d.application=$app AND m.application=$app RETURN DISTINCT m.mentorId AS mentor_id",
            {"student": student_id, "app": self.APP},
        )
        return (
            [row["mentor_id"] for row in rows]
            if rows is not None
            else super().find_alumni_from_same_department(student_id)
        )


graph_client = GraphManager()
