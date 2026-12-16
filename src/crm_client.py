import time
import httpx

class CRMError(RuntimeError): pass

class CRMClient:
    def __init__(self, base_url: str, token: str | None = None, attempts: int = 4, backoff: float = 0.25):
        self.base_url, self.token, self.attempts, self.backoff = base_url.rstrip("/"), token, attempts, backoff
    def _request(self, method: str, path: str, payload=None):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        for attempt in range(self.attempts):
            try:
                response = httpx.request(method, self.base_url + path, json=payload, headers=headers, timeout=5)
            except httpx.RequestError as exc:
                if attempt + 1 == self.attempts: raise CRMError(str(exc)) from exc
                time.sleep(self.backoff * (2 ** attempt)); continue
            if response.status_code in (401, 403): raise CRMError(f"CRM authentication failed: {response.status_code}")
            if response.status_code == 429 or response.status_code >= 500:
                if attempt + 1 == self.attempts: raise CRMError(f"CRM retry limit reached: {response.status_code}")
                time.sleep(self.backoff * (2 ** attempt)); continue
            if not response.is_success: raise CRMError(f"CRM request failed: {response.status_code} {response.text}")
            return response.json()
        raise CRMError("CRM request failed")
    def upsert(self, lead: dict) -> dict:
        return self._request("POST", "/leads", lead)
    def list_leads(self) -> list[dict]:
        return self._request("GET", "/leads")
