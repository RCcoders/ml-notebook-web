# app/api/notebook.py
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
import uuid
import time
from datetime import datetime

from app.schemas.notebook import CodeExecution, CodeExecutionResponse
from app.services.notebook_exec import NotebookExecutor

router = APIRouter()
executor = NotebookExecutor()

@router.post("/execute", response_model=CodeExecutionResponse)
async def execute_code(request: CodeExecution, user_id: str = "test-user"):
    """
    Execute Python code securely in a sandbox.
    """
    try:
        result = await executor.execute_code(
            code=request.code,
            user_id=user_id,
            session_id=request.session_id,
            language=request.language
        )
        
        return CodeExecutionResponse(
            id=result.get("execution_id"),
            stdout=result.get("output"),
            stderr=result.get("stderr"), 
            error=result.get("error"),
            execution_time=result.get("execution_time"),
            status=result.get("status"),
            created_at=datetime.now()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Execution failed: {str(e)}")

@router.get("/health")
async def notebook_health():
    """Health check for notebook service"""
    return {
        "service": "notebook_executor",
        "status": "healthy",
        "timestamp": datetime.now()
    }

@router.post("/execute-safe")
async def execute_code_safe(request: CodeExecution):
    """Execute Python code with in-memory execution (faster but less secure)"""
    
    if not request.code.strip():
        raise HTTPException(status_code=400, detail="Code cannot be empty")
    
    execution_id = str(uuid.uuid4())
    start_time = time.time()
    
    # Use the safe execution method
    result = executor._execute_code_safe(request.code)
    execution_time = time.time() - start_time
    
    return {
        "id": execution_id,
        "stdout": result.get("stdout"),
        "stderr": result.get("stderr"), 
        "error": result.get("error"),
        "execution_time": execution_time,
        "status": result.get("status"),
        "created_at": datetime.now()
    }