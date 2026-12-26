"""Request and response contracts. Unknown fields and non-finite numbers are rejected."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from hemoscope_ml.rules import Circumstances

from ..domain.entities import Role, Severity


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


Username = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.\-]{3,32}$")]
Password = Annotated[str, StringConstraints(min_length=12, max_length=128)]
Code = Annotated[str, StringConstraints(pattern=r"^\d{6}$")]  # from an authenticator app


class LoginRequest(Strict):
    username: Username
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    code: Code | None = None


OldPassword = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class RegisterRequest(Strict):
    username: Username
    password: Password


class ResetRequest(Strict):
    username: Username
    recovery_code: Annotated[str, StringConstraints(min_length=1, max_length=64)]
    new_password: Password


class PasswordChange(Strict):
    current_password: OldPassword
    new_password: Password


class PasswordConfirm(Strict):
    password: OldPassword


class CodeConfirm(Strict):
    code: Code


class PasswordAndCode(Strict):
    password: OldPassword
    code: Code


class NewApiKey(Strict):
    name: str = Field(min_length=1, max_length=40, pattern=r"^[^\x00-\x1f<>]+$")
    password: str = Field(min_length=1, max_length=128)


class ApiKeyView(BaseModel):
    id: int
    name: str
    prefix: str
    created_at: datetime
    last_used_at: datetime | None


class ApiKeyCreated(ApiKeyView):
    key: str


class TwoStepStatus(BaseModel):
    enabled: bool


class TwoStepSetup(BaseModel):
    secret: str  # to type into the app when its camera cannot be used
    uri: str
    qr: str  # the same address as a picture, in a data: URL


class RecoveryCodeResponse(BaseModel):
    recovery_code: str


class SessionResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in: int
    username: str
    role: Role
    recovery_code: str | None = None  # shown once, when an account is made or reset


class UserCreate(Strict):
    username: Username
    password: Password
    role: Role = Role.ANALYST


class UserState(Strict):
    active: bool


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    role: Role
    active: bool


class AuditResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    at: datetime
    actor: str
    action: str
    detail: str
    ip: str


# what the account calls the person tested, in any language; no control characters or markup
PersonName = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=64, pattern=r"^[^\x00-\x1f<>]*$")
]
AnalyteKey = Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{2,20}$")]


class Measurement(Strict):
    value: float
    unit: str | None = Field(None, max_length=20)  # the catalogue's unit when left out


class AssessRequest(Strict):
    age: int = Field(ge=18, le=120)
    sex: Literal["male", "female"]
    pregnant: bool = False
    trimester: Literal[1, 2, 3] | None = None
    cigarettes: int = Field(0, ge=0, le=100)  # a day
    elevation: int = Field(0, ge=0, le=6000)  # metres above sea level
    values: dict[AnalyteKey, Measurement] = Field(min_length=1, max_length=60)

    def circumstances(self) -> Circumstances:
        pregnant = self.pregnant and self.sex == "female"
        return Circumstances(pregnant, self.trimester if pregnant else None, self.cigarettes, self.elevation)


class ReportRequest(AssessRequest):
    person: PersonName = ""
    taken_on: date

    @field_validator("taken_on")
    @classmethod
    def _past(cls, day: date) -> date:
        if not date(1950, 1, 1) <= day <= date.today():
            raise ValueError("not a past date")
        return day


class HeartRequest(Strict):
    country: Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")]
    age: int = Field(ge=40, le=80)  # the ages the equations are for
    sex: Literal["male", "female"]
    pressure: int = Field(ge=70, le=250)  # the top (systolic) number, mmHg
    smoker: bool = False
    diabetes: bool = False
    cholesterol: Measurement | None = None
    bmi: float | None = Field(None, ge=10, le=80)


class HeartView(BaseModel):
    risk: float
    measure: Literal["cholesterol", "bmi"]
    without_smoking: float | None
    at_pressure_120: float | None


class FlagView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    analyte: str
    status: str
    low: float | None
    high: float | None


class FindingView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    code: str
    urgency: str
    analytes: list[str]
    causes: list[str]
    tests: list[str]


class ScreenView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    target: str
    test: str
    probability: float
    band: str
    usual: float
    variant: str
    reasons: list[tuple[str, float]]


class AssessmentView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    urgency: str
    flags: list[FlagView]
    findings: list[FindingView]
    screens: list[ScreenView]
    computed: dict[str, float]
    next_tests: list[str]
    haemoglobin_limit: float | None


class ReportSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    person: str
    taken_on: date
    urgency: Severity
    values: dict[str, float]
    age: int
    male: bool
    pregnant: bool
    trimester: int | None
    cigarettes: int
    elevation: int
    created_at: datetime


class ReportDetail(ReportSummary):
    assessment: AssessmentView


class ReportPage(BaseModel):
    items: list[ReportSummary]
    total: int
