
import os
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()


class APIError(Exception):
    def __init__(self, message: str, status_code: int = 0):
        super().__init__(message)
        self.status_code = status_code


class JobHunterAPI:
    def __init__(self, session_token: str | None = None):
        self.base_url = os.environ["N8N_BASE_URL"].rstrip("/")
        self.api_key = os.environ["N8N_API_KEY"]
        self.session_token = session_token

    def _headers(self) -> dict[str, str]:
        headers = {
            "X-API-Key": self.api_key
        }

        if self.session_token:
            headers["X-Session-Token"] = self.session_token

        return headers

    def _request(
        self,
        method: str,
        endpoint: str,
        timeout: float = 60,
        **kwargs: Any,
    ) -> dict:
        url = f"{self.base_url}/webhook/api/{endpoint}"

        try:
            with httpx.Client(timeout=timeout) as client:
                response = client.request(
                    method=method,
                    url=url,
                    headers=self._headers(),
                    **kwargs,
                )

        except httpx.TimeoutException as exc:
            raise APIError(
                "The request timed out. Please check its status "
                "before retrying."
            ) from exc

        except httpx.RequestError as exc:
            raise APIError(
                "Unable to connect to the Job Hunter backend."
            ) from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise APIError(
                "The backend returned an invalid response.",
                response.status_code,
            ) from exc

        if response.is_error:
            message = (
                data.get("error")
                or data.get("message")
                or "An unexpected API error occurred."
            ) if isinstance(data, dict) else "An unexpected API error occurred."

            raise APIError(
                str(message),
                response.status_code,
            )

        if not isinstance(data, dict):
            raise APIError("Unexpected API response format.")

        return data

    def create_session(self) -> dict:
        data = self._request("POST", "session")
        self.session_token = data["session_token"]
        return data

    def get_user_data(self) -> dict:
        return self._request("GET", "user")

    def upload_cv(
        self,
        filename: str,
        content: bytes,
    ) -> dict:
        return self._request(
            "POST",
            "profile",
            timeout=180,
            files={
                "CV": (
                    filename,
                    content,
                    "application/pdf",
                )
            },
        )

    def save_preferences(
        self,
        preferences: dict,
    ) -> dict:
        return self._request(
            "POST",
            "preferences",
            json=preferences,
        )

    def search_jobs(self) -> dict:
        return self._request(
            "POST",
            "search",
            timeout=300,
        )

    def get_results(
        self,
        execution_id: str | None = None,
    ) -> dict:
        params = {}

        if execution_id:
            params["execution_id"] = execution_id

        return self._request(
            "GET",
            "results",
            params=params,
        )

    def connect_telegram(self) -> dict:
        return self._request(
            "POST",
            "telegram/connect",
        )

    def save_schedule(
        self,
        schedule: dict,
    ) -> dict:
        return self._request(
            "POST",
            "schedule",
            json=schedule,
        )
