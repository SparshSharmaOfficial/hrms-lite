from fastapi import FastAPI, HTTPException, Body
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
from bson import ObjectId
import os

app = FastAPI()

# --- DATABASE CONNECTION ---
from urllib.parse import quote_plus

# --- DATABASE CONNECTION (SAFE MODE) ---
username = "admin"
password = "Password@123"  # <--- MAKE SURE THIS IS YOUR EXACT PASSWORD
cluster = "cluster0.reajlno.mongodb.net" # <--- COPY FROM YOUR ATLAS STRING (between @ and /?)

# This automatically fixes special characters
encoded_username = quote_plus(username)
encoded_password = quote_plus(password)

MONGO_URI = f"mongodb+srv://{encoded_username}:{encoded_password}@{cluster}/?retryWrites=true&w=majority"

client = AsyncIOMotorClient(MONGO_URI)
db = client.hrms_db
employees_collection = db.employees
attendance_collection = db.attendance

# REPLACE WITH YOUR MONGODB ATLAS URL IF DEPLOYING
#MONGO_URI = "mongodb+srv://admin:Password@123@cluster0.reajlno.mongodb.net/?appName=Cluster0" 
#client = AsyncIOMotorClient(MONGO_URI)
#db = client.hrms_db
#employees_collection = db.employees
#attendance_collection = db.attendance

# --- MODELS ---
class PyObjectId(str):
    @classmethod
    def __get_validators__(cls):
        yield cls.validate
    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid ObjectId")
        return str(v)

class EmployeeModel(BaseModel):
    id: Optional[str] = Field(None, alias="_id")
    employee_id: str
    name: str
    email: EmailStr
    department: str

class AttendanceModel(BaseModel):
    employee_id: str
    date: str  # Format YYYY-MM-DD
    status: str # "Present" or "Absent"

# --- API ENDPOINTS ---

# 1. Add Employee
@app.post("/api/employees", response_model=EmployeeModel)
async def create_employee(employee: EmployeeModel):
    employee_dict = employee.dict(exclude={"id"})
    # Check for duplicates
    if await employees_collection.find_one({"employee_id": employee.employee_id}):
        raise HTTPException(status_code=400, detail="Employee ID already exists")
    
    new_employee = await employees_collection.insert_one(employee_dict)
    created_employee = await employees_collection.find_one({"_id": new_employee.inserted_id})
    # Convert _id to string for response
    created_employee["_id"] = str(created_employee["_id"])
    return created_employee

# 2. View Employees
@app.get("/api/employees")
async def get_employees():
    employees = []
    async for employee in employees_collection.find():
        employee["_id"] = str(employee["_id"])
        employees.append(employee)
    return employees

# 3. Mark Attendance
@app.post("/api/attendance")
async def mark_attendance(attendance: AttendanceModel):
    # Validate employee exists
    if not await employees_collection.find_one({"employee_id": attendance.employee_id}):
        raise HTTPException(status_code=404, detail="Employee not found")

    attendance_dict = attendance.dict()
    # Upsert: Update if exists for that day, else insert
    await attendance_collection.update_one(
        {"employee_id": attendance.employee_id, "date": attendance.date},
        {"$set": attendance_dict},
        upsert=True
    )
    return {"message": "Attendance marked successfully"}

# 4. View Attendance (Bonus/Required for UI)
@app.get("/api/attendance/{employee_id}")
async def get_attendance(employee_id: str):
    records = []
    async for record in attendance_collection.find({"employee_id": employee_id}):
        record.pop("_id") # Remove internal ID
        records.append(record)
    return records

# --- SERVE FRONTEND ---
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def read_index():
    return FileResponse('static/index.html')