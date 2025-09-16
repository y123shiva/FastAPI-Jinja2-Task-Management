import time
import uuid
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response, RedirectResponse
from logger import logger


class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        trace_id = str(uuid.uuid4())
        start_time = time.time()

        ip = request.client.host
        logger.info(f"[{trace_id}] IP: {ip}")
        logger.info(f"[{trace_id}] START {request.method} {request.url.path}")

        # ✅ Session Validation for Protected Routes
        protected_paths = ["/dashboard", "/tasks"]
        if any(request.url.path.startswith(p) for p in protected_paths):
            if not request.session.get("username"):
                logger.warning(f"[{trace_id}] Unauthorized access to {request.url.path}, redirecting to /login")
                # Optional: set flash message in session
                request.session["flash"] = "Please log in to continue."
                return RedirectResponse(url="/", status_code=302)

        try:
            # Call the actual route handler
            response = await call_next(request)

            # Read response body
            response_body = b""
            async for chunk in response.body_iterator:
                response_body += chunk

            # Rebuild response to allow reuse of body
            response = Response(
                content=response_body,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type,
            )

            logger.info(f"[{trace_id}] Response Status: {response.status_code}")

        except Exception as e:
            logger.exception(f"[{trace_id}] Exception occurred during request")
            raise

        duration = time.time() - start_time
        logger.info(
            f"[{trace_id}] END {request.method} {request.url.path} - {response.status_code} - Duration: {duration:.3f}s"
        )

        return response
