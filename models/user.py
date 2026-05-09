from pydantic import BaseModel


class UserLogin(BaseModel):
    username: str
    password: str


class PasswordChange(BaseModel):
    old_password: str
    new_password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    is_root: bool = False


class UserSummary(BaseModel):
    username: str
    is_root: bool


class CreateUserRequest(BaseModel):
    username: str
    password: str
