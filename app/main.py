from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import logging
import asyncio
from typing import List, Optional
import os

from retrieval import gather_documents, docs_to_chunks
from embeddings import embed_texts, build_faiss_index, retrieve_top_k
from llm import generate_answer
from cache import get_cached_result, set_cached_result

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="DeepSearch Nexus",
    description="Multi-source RAG System with Real-time Search",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class QueryRequest(BaseModel):
    query: str
    top_k: Optional[int] = 5
    use_cache: Optional[bool] = True

class Citation(BaseModel):
    source: str
    content: str
    confidence: float

class QueryResponse(BaseModel):
    answer: str
    citations: List[Citation]
    processing_time: float
    sources_used: int

@app.post("/ask", response_model=QueryResponse)
async def ask_question(request: QueryRequest):
    """
    Main endpoint for question answering with evidence
    """
    start_time = asyncio.get_event_loop().time()
    
    try:
        # Check cache first
        if request.use_cache:
            cached_result = get_cached_result(request.query)
            if cached_result:
                logger.info(f"Cache hit for query: {request.query}")
                return JSONResponse(content=cached_result)
        
        # Step 1: Gather documents from multiple sources
        logger.info(f"Searching for: {request.query}")
        documents = await gather_documents(request.query)
        
        if not documents:
            raise HTTPException(status_code=404, detail="No relevant documents found")
        
        # Step 2: Process documents into chunks
        chunks = docs_to_chunks(documents)
        logger.info(f"Created {len(chunks)} chunks from {len(documents)} documents")
        
        # Step 3: Create embeddings and build FAISS index
        embeddings = embed_texts(chunks)
        index = build_faiss_index(embeddings)
        
        # Step 4: Retrieve top-k relevant chunks
        query_embedding = embed_texts([request.query])[0]
        top_indices, scores = retrieve_top_k(index, query_embedding, request.top_k)
        
        # Step 5: Prepare evidence for LLM
        evidence_chunks = [chunks[i] for i in top_indices]
        evidence_scores = [float(score) for score in scores]
        
        # Step 6: Generate answer with citations
        answer, citations = await generate_answer(request.query, evidence_chunks, evidence_scores)
        
        # Prepare response
        processing_time = asyncio.get_event_loop().time() - start_time
        response = {
            "answer": answer,
            "citations": citations,
            "processing_time": round(processing_time, 2),
            "sources_used": len(citations)
        }
        
        # Cache the result
        if request.use_cache:
            set_cached_result(request.query, response)
        
        return response
        
    except Exception as e:
        logger.error(f"Error processing query: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "DeepSearch Nexus"}

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "DeepSearch Nexus API",
        "version": "1.0.0",
        "endpoints": {
            "ask": "/ask (POST)",
            "health": "/health (GET)"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )