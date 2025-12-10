from Database.postgres_db import Base,engine
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from Router import pdf_analysis, data
from dotenv import load_dotenv              












# Create tables (for dev; in prod, use Alembic)
Base.metadata.create_all(bind=engine)

#app = FastAPI(lifespan=lifespan)
app = FastAPI()

# origins = [
#   ""
# ]

app.add_middleware(
    CORSMiddleware,
    allow_origins="*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(pdf_analysis.router, prefix="/api")
app.include_router(data.router, prefix="/data", tags=["Data"])




if __name__ == "__main__":
    uvicorn.run("main:app",  port=4000, reload=True)




#http://127.0.0.1:4000/docs

# git hub push test