"""Adds fictional mentorship activity to a running local application, through its own API.

Run it once, on a database created with `python -m app.db.migrate --seed-demo`, so dashboards
and screenshots show realistic content:

    python scripts/demo_activity.py

Every person here is invented. All accounts use the demo password from the README.
"""

import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = "http://127.0.0.1:8000/api/v1"
PASSWORD = "Password123!"
IST = timezone(timedelta(hours=5, minutes=30))


def call(method, path, token=None, data=None):
    request = urllib.request.Request(
        BASE + path,
        method=method,
        data=None if data is None else json.dumps(data).encode(),
        headers={"Content-Type": "application/json"} | ({"Authorization": f"Bearer {token}"} if token else {}),
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            body = response.read()
            return json.loads(body) if body else None
    except urllib.error.HTTPError as error:
        sys.exit(f"{method} {path} failed with {error.code}: {error.read().decode()}")


def sign_in(name):
    return call("POST", "/auth/login", data={"email": f"{name}@alumniconnect.edu", "password": PASSWORD})


def at(days, hour, minute=0):
    day = datetime.now(IST) + timedelta(days=days)
    return day.replace(hour=hour, minute=minute, second=0, microsecond=0)


SKILLS = {item["skill_name"]: item["skill_id"] for item in call("GET", "/catalogues/skills")}
DOMAINS = {item["domain_name"]: item["domain_id"] for item in call("GET", "/catalogues/domains")}
ML, CLOUD, WEB, SYSTEMS, DATA = (
    DOMAINS[name]
    for name in (
        "Machine Learning & AI",
        "Cloud Computing & DevOps",
        "Full-Stack Web Engineering",
        "Distributed Systems & Microservices",
        "Data Engineering & Analytics",
    )
)

MENTORS = [
    # email, name, title, years, company, department, mentee limit, domain, skills, summary
    ("ananya.iyer", "Ananya Iyer", "Staff Data Engineer", 9, 1, 1, 4, DATA, ["Python", "SQL & RDBMS", "AWS"],
     "Builds streaming data platforms. Happy to help with SQL depth, data modelling and interview preparation."),
    ("kabir.mehta", "Kabir Mehta", "Site Reliability Engineer", 7, 2, 4, 3, CLOUD, ["Kubernetes", "Docker", "AWS"],
     "Keeps payment systems online. Mentors on Kubernetes, incident response and a first job in operations."),
    ("meera.nair", "Meera Nair", "Applied Scientist", 6, 3, 1, 3, ML, ["Machine Learning", "Python", "MLOps & CI/CD"],
     "Works on search ranking. Reviews ML projects and helps students turn coursework into a portfolio."),
    ("arjun.desai", "Arjun Desai", "Backend Engineer", 5, 3, 1, 2, SYSTEMS, ["Distributed Systems", "FastAPI", "SQL & RDBMS"],
     "Designs high-traffic APIs. Focuses on system design fundamentals and code review."),
]  # fmt: skip

STUDENTS = [
    # email, name, number, department, goal, domain, skills
    ("ishita.kulkarni", "Ishita Kulkarni", "PES1UG23CS114", 1, "Data Engineering & Analytics", DATA, ["SQL & RDBMS", "Python"]),
    ("rahul.menon", "Rahul Menon", "PES1UG22IS047", 4, "Cloud Computing & DevOps", CLOUD, ["Docker", "AWS"]),
    ("diya.banerjee", "Diya Banerjee", "PES1UG23CS162", 1, "Full-Stack Web Engineering", WEB, ["React", "FastAPI"]),
    ("karthik.reddy", "Karthik Reddy", "PES1UG22AM031", 3, "Machine Learning & AI", ML, ["Machine Learning", "Python"]),
    ("neha.joshi", "Neha Joshi", "PES1UG24CS088", 1, "Distributed Systems & Microservices", SYSTEMS, ["Data Structures & Algorithms", "SQL & RDBMS"]),
]  # fmt: skip

people = {name: sign_in(name) for name in ("rohit.verma", "sneha.rao", "vikram.joshi", "aarav.sharma", "priya.patel")}

for email, name, title, years, company, department, limit, domain, skills, summary in MENTORS:
    people[email] = call("POST", "/auth/register/mentor", data={
        "email": f"{email}@alumniconnect.edu", "password": PASSWORD, "display_name": name, "job_title": title,
        "years_experience": years, "current_company_id": company, "alumni_department_id": department,
        "max_active_mentees": limit, "professional_summary": summary,
    })  # fmt: skip
    token = people[email]["access_token"]
    call("POST", "/mentors/domains", token, {"domain_id": domain, "expertise_level": "EXPERT", "years_experience": years, "is_primary": True})  # fmt: skip
    for skill in skills:
        call("POST", "/mentors/skills", token, {"skill_id": SKILLS[skill], "proficiency_level": "EXPERT", "years_experience": years})  # fmt: skip

for email, name, number, department, goal, domain, skills in STUDENTS:
    people[email] = call("POST", "/auth/register/student", data={
        "email": f"{email}@alumniconnect.edu", "password": PASSWORD, "display_name": name, "student_number": number,
        "department_id": department, "programme": "B.Tech", "batch_year": 2023, "expected_graduation_year": 2027,
        "career_goal": goal,
    })  # fmt: skip
    call("PUT", "/students/skills-and-domains", people[email]["access_token"], {
        "skills": [{"skill_id": SKILLS[s], "proficiency_level": "INTERMEDIATE", "years_experience": 1} for s in skills],
        "domains": [{"domain_id": domain, "priority_order": 1}],
    })  # fmt: skip


def ask(student, mentor, domain, message):
    return call("POST", "/requests/", people[student]["access_token"], {
        "mentor_user_id": people[mentor]["user_id"], "domain_id": domain, "request_message": message,
    })  # fmt: skip


def pair(student, mentor, domain, message):
    request = ask(student, mentor, domain, message)
    return call("POST", f"/requests/{request['request_id']}/accept", people[mentor]["access_token"], {})


def slot(mentor, days, hour, minute=0):
    start = at(days, hour, minute)
    return call("POST", "/availability/", people[mentor]["access_token"], {
        "starts_at": start.isoformat(), "ends_at": (start + timedelta(minutes=45)).isoformat(),
    })  # fmt: skip


def book(student, mentor, allocation, days, hour, kind="MENTORSHIP"):
    opening = slot(mentor, days, hour)
    return call("POST", "/bookings/", people[student]["access_token"], {
        "availability_id": opening["availability_id"], "allocation_id": allocation["allocation_id"],
        "booking_type": kind, "idempotency_key": f"demo-{opening['availability_id']}",
    })  # fmt: skip


def complete(student, mentor, booking, summary, observations, improve, steps, skill, result, rating=None, review=None):
    sessions = call("GET", "/sessions/mentor", people[mentor]["access_token"])
    session = next(s for s in sessions if s["booking_id"] == booking["booking_id"])
    call("POST", f"/sessions/{session['session_id']}/outcome", people[mentor]["access_token"], {
        "new_status": "COMPLETED", "discussion_summary": summary, "performance_observations": observations,
        "improvement_areas": improve, "next_steps": steps,
        "skill_assessments": [{"skill_id": SKILLS[skill], "assessment_result": result}],
    })  # fmt: skip
    if rating:
        call("POST", "/reviews/mentor-review", people[student]["access_token"], {
            "session_id": session["session_id"], "rating": rating, "review_text": review,
        })  # fmt: skip


aarav = pair("aarav.sharma", "rohit.verma", ML, "I have built two course projects in scikit-learn and want to learn how models reach production.")  # fmt: skip
complete("aarav.sharma", "rohit.verma", book("aarav.sharma", "rohit.verma", aarav, 1, 10),
         "Walked through the recommender project from raw events to an offline evaluation, then discussed how to monitor it.",
         "Explains trade-offs clearly and asks good questions about data quality.",
         "Write tests for feature code before training.",
         "Add a baseline model, then compare it with the current one on a held-out week.",
         "Machine Learning", "DEVELOPING", 5, "Rohit showed me exactly what was missing from my project.")  # fmt: skip
book("aarav.sharma", "rohit.verma", aarav, 5, 17, "MOCK_INTERVIEW")
slot("rohit.verma", 6, 11)
slot("rohit.verma", 8, 18, 30)

priya = pair("priya.patel", "sneha.rao", CLOUD, "I would like a study plan for Kubernetes and feedback on my first cluster.")
complete("priya.patel", "sneha.rao", book("priya.patel", "sneha.rao", priya, 2, 16),
         "Reviewed a three-service deployment and fixed its health checks.", "Comfortable with YAML, learning networking.",
         "Practise reading events before changing manifests.", "Deploy the same app with Helm.",
         "Kubernetes", "DEVELOPING", 4, "Very practical session with clear homework.")  # fmt: skip

ishita = pair("ishita.kulkarni", "ananya.iyer", DATA, "My goal is a data engineering internship next summer.")
complete("ishita.kulkarni", "ananya.iyer", book("ishita.kulkarni", "ananya.iyer", ishita, 1, 15),
         "Practised window functions and modelled an orders dataset.", "Strong SQL, quick to spot duplicates.",
         "Learn partitioning.", "Rebuild the model as daily partitions.",
         "SQL & RDBMS", "PROFICIENT", 5, "I finally understand window functions.")  # fmt: skip

rahul = pair("rahul.menon", "kabir.mehta", CLOUD, "I run a home lab and want to move into site reliability.")
complete("rahul.menon", "kabir.mehta", book("rahul.menon", "kabir.mehta", rahul, 3, 18),
         "Ran a mock incident using a broken staging service.", "Calm under pressure.", "Write down hypotheses first.",
         "Prepare a short incident report.", "Docker", "PROFICIENT", 5, "The mock incident was brilliant.")  # fmt: skip

karthik = pair("karthik.reddy", "meera.nair", ML, "Could you review my image classification project?")
book("karthik.reddy", "meera.nair", karthik, 4, 19)
pair("diya.banerjee", "vikram.joshi", WEB, "I want to improve the structure of my React applications.")

ask("aarav.sharma", "ananya.iyer", DATA, "I would like to understand how feature pipelines are built and scheduled.")
ask("neha.joshi", "arjun.desai", SYSTEMS, "I am preparing for system design interviews and need a place to start.")
ask("karthik.reddy", "rohit.verma", ML, "I have trained a few vision models and would like advice on choosing a final-year project.")  # fmt: skip
ask("priya.patel", "rohit.verma", ML, "I work mostly on infrastructure and want to learn how ML teams use it day to day.")
declined = ask("ishita.kulkarni", "arjun.desai", SYSTEMS, "I would like to learn how event-driven services are designed.")
call("POST", f"/requests/{declined['request_id']}/reject", people["arjun.desai"]["access_token"],
     {"decision": "REJECT", "decision_reason": "I am away until February. Please ask again then."})  # fmt: skip

print("Demo activity added")
