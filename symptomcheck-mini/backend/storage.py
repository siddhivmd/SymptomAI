"""Anonymous consultation logging to Supabase (Postgres) via its REST API.

Enabled only when SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are set; otherwise every call is a
no-op, so local development, tests and the benchmark never need a database.
Writes run as FastAPI background tasks after the reply is sent, and failures are logged, never
raised: storage must not slow down or break a consultation.

Schema: supabase/migrations/*_consultations.sql
"""
import logging
import os
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger("storage")

TABLE = "consultations"
TIMEOUT_S = 10.0


def _error_summary(res: httpx.Response) -> str:
    """Error code and message only. PostgREST's "details" can echo the whole failing row,
    i.e. the patient's messages, which must not end up in server logs."""
    try:
        body = res.json()
        return f"{body.get('code', '')} {body.get('message', '')}".strip()
    except Exception:
        return ""


class ConsultationStore:
    def __init__(self, url: Optional[str] = None, service_key: Optional[str] = None,
                 transport: Optional[httpx.AsyncBaseTransport] = None):
        self.url = (url if url is not None else os.getenv("SUPABASE_URL", "")).strip().rstrip("/")
        # Service-role key: server-side only. It bypasses row-level security, so never ship it to a client.
        self.service_key = (service_key if service_key is not None else os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")).strip()
        self._transport = transport  # injectable for tests
        if self.enabled:
            logger.info("Consultation storage enabled (Supabase).")
        else:
            logger.info("Consultation storage disabled: SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY not set.")

    @property
    def enabled(self) -> bool:
        return bool(self.url and self.service_key)

    async def save_consultation(
        self,
        *,
        consultation_id: str,
        client: str,
        arm: str,
        model: str,
        messages: List[Dict[str, str]],
        complete: bool,
        ddx_result: Optional[Dict[str, Any]],
        explanation: Optional[Dict[str, Any]],
        red_flags: List[str],
    ) -> bool:
        """Insert or update the consultation row. Returns True on success; never raises."""
        if not self.enabled:
            return False
        row = {
            "id": consultation_id,
            "client": client,
            "arm": arm,
            "model": model,
            "patient_turns": sum(m.get("role") == "patient" for m in messages),
            "messages": messages,
            "complete": complete,
            "ddx_result": ddx_result,
            "explanation": explanation,
            "red_flags": red_flags,
        }
        headers = {
            "apikey": self.service_key,
            "Authorization": f"Bearer {self.service_key}",
            "Content-Type": "application/json",
            # Upsert on the primary key; created_at keeps its value from the first insert.
            "Prefer": "resolution=merge-duplicates,return=minimal",
        }
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_S, transport=self._transport) as http:
                res = await http.post(f"{self.url}/rest/v1/{TABLE}", json=row, headers=headers)
            if res.status_code >= 300:
                logger.warning(f"Saving consultation {consultation_id} failed: HTTP {res.status_code} {_error_summary(res)}")
                return False
            return True
        except Exception as e:
            logger.warning(f"Saving consultation {consultation_id} failed: {e}")
            return False
