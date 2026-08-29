from fastapi import Request
from fastapi.responses import JSONResponse

class SecureForensException(Exception):
    def __init__(self, error_code: str, message: str, status_code: int = 400, details: dict = None):
        self.error_code = error_code
        self.message = message
        self.status_code = status_code
        self.details = details or {}

def register_exception_handlers(app):
    @app.exception_handler(SecureForensException)
    async def secure_forens_exception_handler(request: Request, exc: SecureForensException):
        # Retrieve operation_id from request state (injected by middleware)
        operation_id = getattr(request.state, "operation_id", "UNKNOWN")
        
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error_code": exc.error_code,
                "message": exc.message,
                "operation_id": operation_id,
                "details": exc.details
            }
        )
    
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        operation_id = getattr(request.state, "operation_id", "UNKNOWN")
        # In a real production system we log `exc` but DO NOT return the stack trace
        from app.core.logger import logger
        logger.error(f"Unhandled server error: {str(exc)}", extra={"operation_id": operation_id, "error_code": "INTERNAL_SERVER_ERROR"})
        
        return JSONResponse(
            status_code=500,
            content={
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected internal server error occurred.",
                "operation_id": operation_id,
                "details": {}
            }
        )
