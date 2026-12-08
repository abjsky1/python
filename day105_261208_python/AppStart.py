import uvicorn
from fastapi import FastAPI
from Controller import router
app = FastAPI()
app.include_router(router)

# fast api 실행
if __name__ == "__main__" :
    uvicorn.run("AppStart:app",
                host="127.0.0.1",
                port=8000, reload=True)

