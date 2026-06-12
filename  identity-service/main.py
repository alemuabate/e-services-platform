
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

users = {}


class User(BaseModel):
	email: str
	password: str


@app.post("/register")
def register(user: User):
	users[user.email] = user.password
	return {"message": "User registered"}


@app.post("/login")
def login(user: User):
	if users.get(user.email) == user.password:
		return {"token": "fake-jwt-token"}
	return {"error": "invalid credentials"}
