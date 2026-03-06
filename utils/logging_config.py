import logging
import sys
import json_log_formatter

logger = logging.getLogger("app")
handler = logging.StreamHandler(sys.stdout)
formatter = json_log_formatter.JSONFormatter()

handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.INFO)