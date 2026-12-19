"""AlumniConnect Pydantic Schemas for Authentication and Identity"""

from typing import Annotated, Optional
from pydantic import ConfigDict, AfterValidator, BaseModel, Field, StringConstraints


def _fits_bcrypt(password: str) -> str:
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 bytes")
    return password


Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=254,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    ),
]
NewPassword = Annotated[str, Field(min_length=8), AfterValidator(_fits_bcrypt)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
StudentNumber = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]
Year = Annotated[int, Field(ge=1950, le=2100)]


class LoginRequest(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=1024)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    role: str
    display_name: str
    email: str


class UserOut(BaseModel):
    user_id: int
    role_id: int
    role_code: str
    email: str
    display_name: str
    account_status: str

    model_config = ConfigDict(from_attributes=True)


class RegisterStudentRequest(BaseModel):
    email: Email
    password: NewPassword
    display_name: Name
    student_number: StudentNumber
    department_id: int
    programme: Name
    batch_year: Year
    expected_graduation_year: Optional[Year] = None
    career_goal: Optional[str] = None
    bio: Optional[str] = None


class RegisterMentorRequest(BaseModel):
    email: Email
    password: NewPassword
    display_name: Name
    alumni_department_id: int
    current_company_id: Optional[int] = None
    job_title: Name
    years_experience: float = Field(ge=0, le=80)
    max_active_mentees: int = Field(2, ge=0, le=100)
    professional_summary: Optional[str] = None
