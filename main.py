from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import routes
from db import Base, engine

app = FastAPI()

# ✅ ADD THIS BLOCK (VERY IMPORTANT)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # for development (later restrict)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)

app.include_router(routes.router)

@app.get("/")
def root():
    return {"message": "Auth API running"}