from fastapi import FastAPI
from regintel.api.schemas import QuestionRequest, QuestionResponse
from regintel.services.rag_pipeline import run_rag_pipeline

app = FastAPI(
    title= "RegIntel API",
    description="RAG-powred RBI regulatory research asistant",
    version="1.0.0"

)

@app.get("/")
def root():
    return{
        "message":"welcome to regintel api",
        "status":"running"
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "RegIntel API"
    }

@app.post("/ask", response_model=QuestionResponse)
def ask_question(request: QuestionRequest) -> QuestionResponse:

    result = run_rag_pipeline(
        question=request.question,
        top_k=request.top_k
    )

    return result