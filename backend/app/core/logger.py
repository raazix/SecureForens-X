import logging
import sys
import json
from datetime import datetime

class JSONFormatter(logging.Formatter):
    def format(self, record):
        log_record = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger_name": record.name,
            "event": record.getMessage(),
        }
        
        # Inject standard operation_id or correlation contexts if present on the record
        if hasattr(record, "operation_id"):
            log_record["operation_id"] = record.operation_id
        if hasattr(record, "case_id"):
            log_record["case_id"] = record.case_id
        if hasattr(record, "error_code"):
            log_record["error_code"] = record.error_code

        if record.exc_info:
            log_record["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_record)

def setup_logger(name: str = "secureforens"):
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    
    # Prevent duplicate handlers if called multiple times
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JSONFormatter())
        logger.addHandler(handler)
        
    return logger

logger = setup_logger()
