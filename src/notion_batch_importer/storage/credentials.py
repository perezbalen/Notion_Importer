from __future__ import annotations

import keyring
from keyring.errors import KeyringError


class CredentialStoreError(RuntimeError):
    pass


class CredentialStore:
    def __init__(self, service_name: str = "notion-batch-importer", username: str = "default-user") -> None:
        self.service_name = service_name
        self.username = username

    def save_token(self, token: str) -> None:
        try:
            keyring.set_password(self.service_name, self.username, token)
        except KeyringError as exc:
            raise CredentialStoreError(str(exc)) from exc

    def load_token(self) -> str | None:
        try:
            return keyring.get_password(self.service_name, self.username)
        except KeyringError as exc:
            raise CredentialStoreError(str(exc)) from exc
