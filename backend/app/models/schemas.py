from datetime import datetime, timedelta, timezone
from typing import Annotated, List, Literal, Optional

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

ItemCategory = Literal[
    "Electronics",
    "ID Cards",
    "Wallets",
    "Books",
    "Clothing",
    "Bags",
    "Accessories",
    "Keys",
    "Other",
]

ReportStatus = Literal[
    "Reported",
    "Under Investigation",
    "Potential Match Found",
    "Awaiting Verification",
    "Verification Passed",
    "Awaiting Handover",
    "Recovered",
    "Closed",
    "Disputed",
]

UserRole = Literal["student", "campus_admin", "super_admin"]


class RequestModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class RegisterRequest(RequestModel):
    email: str = Field(min_length=5, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: Annotated[str, StringConstraints(strip_whitespace=False, min_length=8, max_length=128)]
    full_name: str = Field(min_length=2, max_length=120)
    student_id: Optional[str] = Field(default=None, max_length=40)
    department: Optional[str] = Field(default=None, max_length=100)
    campus_id: Optional[str] = Field(default=None, max_length=80)


class LoginRequest(RequestModel):
    email: str = Field(min_length=5, max_length=254)
    password: Annotated[str, StringConstraints(strip_whitespace=False, min_length=1, max_length=128)]


class ForgotPasswordRequest(RequestModel):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ProfileUpdateRequest(RequestModel):
    full_name: Optional[str] = Field(default=None, max_length=120)
    student_id: Optional[str] = Field(default=None, max_length=40)
    phone: Optional[str] = Field(default=None, max_length=40)
    department: Optional[str] = Field(default=None, max_length=100)
    email_notifications: Optional[bool] = None
    push_notifications: Optional[bool] = None
    fcm_token: Optional[str] = Field(default=None, max_length=1024)


def reject_future_report_time(value: datetime) -> datetime:
    if value > datetime.now(timezone.utc) + timedelta(minutes=5):
        raise ValueError("Report time must be in the past")
    return value


ReportTime = Annotated[AwareDatetime, AfterValidator(reject_future_report_time)]


class LostReportCreate(RequestModel):
    item_name: str = Field(min_length=2, max_length=200)
    category: ItemCategory
    description: str = Field(min_length=5, max_length=2000)
    last_known_location: str = Field(min_length=2, max_length=200)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    lost_at: ReportTime
    distinguishing_characteristics: str = Field(default="", max_length=1000)
    private_verification_notes: str = Field(default="", max_length=1000)
    contact_preference: str = Field(default="in_app", max_length=40)
    campus_id: Optional[str] = Field(default=None, max_length=80)
    image_id: Optional[str] = Field(default=None, max_length=80)


class FoundReportCreate(RequestModel):
    item_name: str = Field(min_length=2, max_length=200)
    detected_category: ItemCategory
    description: str = Field(min_length=5, max_length=2000)
    private_identifying_details: str = Field(default="", max_length=1000)
    discovery_location: str = Field(min_length=2, max_length=200)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    found_at: ReportTime
    found_condition: str = Field(default="Good", max_length=60)
    custody_location: str = Field(default="Campus Security & Lost Property Desk", max_length=200)
    campus_id: Optional[str] = Field(default=None, max_length=80)
    image_id: Optional[str] = Field(default=None, max_length=80)


class MatchActionRequest(RequestModel):
    action: Literal["start_verification", "reject", "flag_admin"]
    reason: Optional[str] = Field(default=None, max_length=500)


class VerificationAnswerItem(RequestModel):
    question_id: str = Field(min_length=1, max_length=80)
    answer: str = Field(min_length=1, max_length=1000)


class VerificationSubmitRequest(RequestModel):
    answers: List[VerificationAnswerItem] = Field(min_length=1, max_length=10)


class AdminVerificationReviewRequest(RequestModel):
    decision: Literal["approve", "reject", "dispute"]
    notes: str = Field(default="", max_length=1000)


class RecoveryScheduleRequest(RequestModel):
    custody_location: str = Field(min_length=2, max_length=200)
    scheduled_handover_at: AwareDatetime
    notes: Optional[str] = Field(default=None, max_length=1000)


class RecoveryConfirmRequest(RequestModel):
    role: Literal["owner", "authority"]
    handover_code: str = Field(min_length=1, max_length=40)


class SystemSettingsUpdate(RequestModel):
    weight_image: float = Field(ge=0.0, le=1.0)
    weight_description: float = Field(ge=0.0, le=1.0)
    weight_location: float = Field(ge=0.0, le=1.0)
    weight_time: float = Field(ge=0.0, le=1.0)
    weight_category: float = Field(ge=0.0, le=1.0)
    threshold_strong: float = Field(ge=0.0, le=100.0)
    threshold_possible: float = Field(ge=0.0, le=100.0)
    threshold_weak: float = Field(ge=0.0, le=100.0)


class UserRoleUpdateRequest(RequestModel):
    role: UserRole
    is_active: Optional[bool] = None
