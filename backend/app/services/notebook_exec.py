# app/services/notebook_exec.py
import subprocess
import tempfile
import os
import sys
import io
import traceback
import time
import uuid
import signal
from typing import Dict, Optional
from datetime import datetime

class TimeoutError(Exception):
    pass

def timeout_handler(signum, frame):
    raise TimeoutError("Code execution timeout")

class NotebookExecutor:
    def __init__(self):
        self.timeout_seconds = 10  # Maximum execution time
        self.max_memory = 100 * 1024 * 1024  # 100MB memory limit
    
    async def execute_code(
        self, 
        code: str, 
        user_id: str = "anonymous", 
        session_id: Optional[str] = None,
        language: str = "python"
    ) -> Dict:
        """Execute Python code safely and return results"""
        
        if not code.strip():
            return {
                "execution_id": str(uuid.uuid4()),
                "output": None,
                "error": "Code cannot be empty",
                "execution_time": 0,
                "status": "error"
            }
        
        if len(code) > 10000:  # 10KB limit
            return {
                "execution_id": str(uuid.uuid4()),
                "output": None,
                "error": "Code too large (max 10KB)",
                "execution_time": 0,
                "status": "error"
            }
        
        execution_id = str(uuid.uuid4())
        start_time = time.time()
        
        # Use subprocess execution for better security
        result = await self._execute_code_subprocess(code)
        
        execution_time = time.time() - start_time
        
        return {
            "execution_id": execution_id,
            "output": result.get("stdout"),
            "error": result.get("error"),
            "stderr": result.get("stderr"),
            "execution_time": execution_time,
            "status": result.get("status", "unknown")
        }
    
    async def _execute_code_subprocess(self, code: str) -> Dict:
        """Execute code in subprocess for better isolation"""
        try:
            # Create temporary file
            with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
                f.write(code)
                temp_file = f.name
            
            # Execute in subprocess with timeout
            start_time = time.time()
            result = subprocess.run(
                [sys.executable, temp_file],
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds
            )
            execution_time = time.time() - start_time
            
            # Clean up
            os.unlink(temp_file)
            
            return {
                "stdout": result.stdout if result.stdout else None,
                "stderr": result.stderr if result.stderr else None,
                "error": result.stderr if result.returncode != 0 else None,
                "status": "success" if result.returncode == 0 else "error",
                "execution_time": execution_time
            }
            
        except subprocess.TimeoutExpired:
            if 'temp_file' in locals():
                os.unlink(temp_file)
            return {
                "stdout": None,
                "stderr": None,
                "error": "Code execution timed out (max 10 seconds)",
                "status": "timeout"
            }
        except Exception as e:
            if 'temp_file' in locals():
                os.unlink(temp_file)
            return {
                "stdout": None,
                "stderr": None,
                "error": str(e),
                "status": "error"
            }
    
    def _execute_code_safe(self, code: str) -> Dict:
        """Execute Python code safely with restrictions (alternative method)"""
        
        # Restricted imports and functions
        restricted_imports = [
            'os', 'subprocess', 'sys', 'importlib', '__import__',
            'eval', 'exec', 'compile', 'open', 'file', 'input',
            'raw_input', 'reload', 'quit', 'exit'
        ]
        
        # Check for restricted keywords
        for restriction in restricted_imports:
            if restriction in code and not any(safe in code for safe in ['print', 'import numpy', 'import pandas', 'import matplotlib']):
                if restriction in ['os', 'subprocess', 'sys'] and f"import {restriction}" in code:
                    return {
                        "stdout": None,
                        "stderr": f"ImportError: '{restriction}' module is restricted for security reasons",
                        "error": f"Security restriction: {restriction} is not allowed",
                        "status": "error"
                    }
        
        # Redirect stdout and stderr
        old_stdout = sys.stdout
        old_stderr = sys.stderr
        stdout_buffer = io.StringIO()
        stderr_buffer = io.StringIO()
        
        try:
            sys.stdout = stdout_buffer
            sys.stderr = stderr_buffer
            
            # Create restricted globals
            safe_globals = {
                '__builtins__': {
                    'print': print,
                    'len': len,
                    'str': str,
                    'int': int,
                    'float': float,
                    'bool': bool,
                    'list': list,
                    'dict': dict,
                    'tuple': tuple,
                    'set': set,
                    'range': range,
                    'enumerate': enumerate,
                    'zip': zip,
                    'map': map,
                    'filter': filter,
                    'sum': sum,
                    'max': max,
                    'min': min,
                    'abs': abs,
                    'round': round,
                    'sorted': sorted,
                    'type': type,
                    'isinstance': isinstance,
                    'hasattr': hasattr,
                    'getattr': getattr,
                    'setattr': setattr,
                    'dir': dir,
                    'help': help,
                    '__name__': '__main__',
                }
            }
            
            # Allow safe imports
            safe_imports = ['math', 'random', 'datetime', 'json']
            for module in safe_imports:
                try:
                    safe_globals['__builtins__'][module] = __import__(module)
                except ImportError:
                    pass
            
            # Set up timeout
            if os.name != 'nt':  # Unix-like systems
                signal.signal(signal.SIGALRM, timeout_handler)
                signal.alarm(self.timeout_seconds)
            
            # Execute the code
            exec(code, safe_globals, {})
            
            if os.name != 'nt':
                signal.alarm(0)  # Cancel timeout
            
            stdout_output = stdout_buffer.getvalue()
            stderr_output = stderr_buffer.getvalue()
            
            return {
                "stdout": stdout_output if stdout_output else None,
                "stderr": stderr_output if stderr_output else None,
                "error": None,
                "status": "success"
            }
            
        except TimeoutError:
            return {
                "stdout": None,
                "stderr": None,
                "error": "Code execution timed out (maximum 10 seconds)",
                "status": "timeout"
            }
        except Exception as e:
            error_traceback = traceback.format_exc()
            return {
                "stdout": stdout_buffer.getvalue() if stdout_buffer.getvalue() else None,
                "stderr": stderr_buffer.getvalue() if stderr_buffer.getvalue() else None,
                "error": f"{type(e).__name__}: {str(e)}",
                "status": "error"
            }
        finally:
            # Restore stdout and stderr
            sys.stdout = old_stdout
            sys.stderr = old_stderr
            if os.name != 'nt':
                signal.alarm(0)