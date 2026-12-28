from typing import List, Optional
from pydantic import BaseModel, Field


class StudentRegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    usn: Optional[str] = Field(default=None, max_length=64)
    department: str = Field(default="General Studies", max_length=120)
    year_of_study: int = Field(default=1, ge=1, le=6)
    semester: int = Field(default=1, ge=1, le=12)
    section: str = Field(default="A", max_length=24)


class StudentLoginRequest(BaseModel):
    identifier: Optional[str] = Field(default=None, max_length=254)  # email or USN
    email: Optional[str] = Field(default=None, max_length=254)       # legacy compat
    password: str = Field(min_length=1, max_length=128)


class CounsellorRegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    designation: str = Field(default="Student Counsellor", max_length=120)
    department: str = Field(default="Student Wellness Centre", max_length=120)
    areas_of_support: List[str] = Field(default_factory=lambda: ["Academic pressure", "Stress"])
    availability_summary: str = Field(default="Mon–Fri, 9:00 AM – 5:00 PM", max_length=255)
    contact_info: str = Field(default="", max_length=255)
    bio: str = Field(default="", max_length=1000)


class CoordinatorRegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    club_name: str = Field(min_length=2, max_length=140)
    club_category: str = Field(default="Wellness and peer support", max_length=80)
    department: str = Field(default="Student Affairs", max_length=120)
    contact_info: str = Field(default="", max_length=255)


class RoleLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    department: Optional[str] = Field(default=None, max_length=120)
    year_of_study: Optional[int] = Field(default=None, ge=1, le=6)
    semester: Optional[int] = Field(default=None, ge=1, le=12)
    section: Optional[str] = Field(default=None, max_length=24)
    phone: Optional[str] = Field(default=None, max_length=32)
    bio: Optional[str] = Field(default=None, max_length=1000)
    designation: Optional[str] = Field(default=None, max_length=120)
    areas_of_support: Optional[List[str]] = None
    availability_summary: Optional[str] = Field(default=None, max_length=255)
    contact_info: Optional[str] = Field(default=None, max_length=255)
    profile_picture_url: Optional[str] = Field(default=None, max_length=500)


class ConsentUpdateRequest(BaseModel):
    scope: str = Field(min_length=3, max_length=64)
    granted: bool


class SuperAdminSetupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=10, max_length=128)


class AcceptAdminInviteRequest(BaseModel):
    token: str = Field(min_length=12, max_length=256)
    name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=10, max_length=128)
