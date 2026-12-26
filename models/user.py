from pydantic import BaseModel, EmailStr, Field


# Signup Model
class UserRegister(BaseModel):
    firstName: str = Field(min_length=2)
    lastName: str = Field(min_length=1)
    mobileNo: str
    email: EmailStr
    password: str = Field(min_length=8)
    profilePhoto: str = ""


# Login Model
class UserLogin(BaseModel):
    email: EmailStr
    password: str