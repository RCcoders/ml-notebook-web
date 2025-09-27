# app/schemas/notebook.py
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class CodeExecution(BaseModel):
    code: str = Field(..., max_length=10000)
    language: str = "python"
    session_id: Optional[str] = None

class CodeExecutionResponse(BaseModel):
    id: str = Field(alias="_id", default=None)
    stdout: Optional[str] = None
    stderr: Optional[str] = None 
    error: Optional[str] = None
    execution_time: Optional[float] = None
    status: str
    created_at: datetime
    
    class Config:
        populate_by_name = True
        allow_population_by_field_name = True

class NotebookCell(BaseModel):
    cell_type: str  # code, markdown, raw
    source: str
    outputs: Optional[List[Dict[str, Any]]] = None
    metadata: Dict[str, Any] = {}

class NotebookCreate(BaseModel):
    title: str = Field(default="Untitled Notebook", max_length=200)
    cells: List[NotebookCell] = []
    metadata: Dict[str, Any] = {}

class NotebookUpdate(BaseModel):
    title: Optional[str] = None
    cells: Optional[List[NotebookCell]] = None
    metadata: Optional[Dict[str, Any]] = None
    is_shared: Optional[bool] = None

class NotebookResponse(BaseModel):
    id: str = Field(alias="_id")
    user_id: str
    title: str
    cells: List[NotebookCell]
    metadata: Dict[str, Any]
    is_active: bool
    is_shared: bool
    collaborators: List[str]
    last_saved: datetime
    created_at: datetime
    updated_at: datetime
    
    class Config:
        populate_by_name = True

class NotebookShare(BaseModel):
    notebook_id: str
    collaborator_emails: List[str] = []
    permissions: str = "read"  # read, write, admin