"""Client HTTP des API PrediBike utilisé par l'application Streamlit."""
from __future__ import annotations

import requests

from predibike import config


class ApiError(Exception):
    pass


class PrediBikeClient:
    def __init__(self, token: str | None = None, data_url: str | None = None, ia_url: str | None = None):
        self.token = token
        self.data_url = data_url or config.API_DATA_URL
        self.ia_url = ia_url or config.API_IA_URL

    @property
    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def _call(self, method: str, url: str, **kwargs):
        try:
            resp = requests.request(method, url, headers=self._headers, timeout=15, **kwargs)
        except requests.RequestException as exc:
            raise ApiError("Service momentanément indisponible, réessayez dans quelques instants.") from exc
        if resp.status_code == 401:
            raise ApiError("Session expirée ou identifiants invalides.")
        if resp.status_code >= 400:
            detail = resp.json().get("detail", resp.text) if resp.headers.get("content-type", "").startswith("application/json") else resp.text
            raise ApiError(f"Erreur {resp.status_code} : {detail}")
        return resp.json()

    def login(self, email: str, password: str) -> str:
        data = self._call("POST", f"{self.ia_url}/auth/token", data={"username": email, "password": password})
        self.token = data["access_token"]
        return self.token

    def communes(self, nom: str | None = None, limit: int = 3000) -> list[dict]:
        params = {"limit": limit}
        if nom:
            params["nom"] = nom
        return self._call("GET", f"{self.data_url}/communes", params=params)

    def stats_commune(self, code_insee: str) -> dict:
        return self._call("GET", f"{self.data_url}/communes/{code_insee}/stats")

    def accidents(self, code_insee: str, limit: int = 1000) -> dict:
        return self._call("GET", f"{self.data_url}/accidents", params={"code_insee": code_insee, "limit": limit})

    def predict_lieu(self, payload: dict) -> dict:
        return self._call("POST", f"{self.ia_url}/predict/lieu", json=payload)

    def feedback(self, id_prediction: int, utile: bool, commentaire: str | None) -> dict:
        return self._call("POST", f"{self.ia_url}/feedback/{id_prediction}", json={"utile": utile, "commentaire": commentaire})

    def model_info(self) -> dict:
        return self._call("GET", f"{self.ia_url}/model/info")
