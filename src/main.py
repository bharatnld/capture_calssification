from Database.postgres_db import Base, engine
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from Router import pdf_analysis, data, email_analysis

# Create tables
Base.metadata.create_all(bind=engine)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins="*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(pdf_analysis.router, prefix="/api")
app.include_router(email_analysis.router, prefix="/api")
app.include_router(data.router, prefix="/data", tags=["Data"])

if __name__ == "__main__":
    uvicorn.run("app:app", port=4000, reload=True)
