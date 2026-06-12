from fastapi import FastAPI
from app.api.router import router

app = FastAPI(title="National Identity Platform")

app.include_router(router)

@app.get("/health")
def health():
    return {"status": "ok"}
