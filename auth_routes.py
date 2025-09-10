# auth_routes.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from pymongo import MongoClient
from passlib.hash import bcrypt
from fastapi.middleware.cors import CORSMiddleware

router = APIRouter()

client = MongoClient("mongodb+srv://kinet:kinet_123@cluster0.kionevp.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0")
db = client["authDB"]
collection = db["users"]

class User(BaseModel):
    email: str
    password: str
    userType: str

class SignupRequest(User):
    confirmPassword: str

@router.post("/signup/")
async def signup(user: SignupRequest):
    if user.password != user.confirmPassword:
        raise HTTPException(status_code=400, detail="Passwords do not match")

    if collection.find_one({"email": user.email}):
        raise HTTPException(status_code=400, detail="Email already exists")

    hashed_password = bcrypt.hash(user.password)

    collection.insert_one({
        "email": user.email,
        "password": hashed_password,
        "userType": user.userType
    })

    return {"message": "User registered successfully"}

@router.post("/login/")
async def login(user: User):
    record = collection.find_one({"email": user.email, "userType": user.userType})
    if not record or not bcrypt.verify(user.password, record["password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    return {"message": "Login successful"}
