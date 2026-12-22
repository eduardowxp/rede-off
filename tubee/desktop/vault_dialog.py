"""Integra o cofre do Tubee ao diálogo compartilhado do Sílica."""
from silica3.vault import VaultDialog as PinDialog, lock_icon
from api_client import TubeeError


class VaultDialog(PinDialog):
    def __init__(self, parent, unlock):
        super().__init__(parent, "Cofre do Tubee")
        self.unlock = unlock
        self.submitted.connect(self.authenticate)

    def authenticate(self, pin):
        try:
            self.unlock(pin)
        except TubeeError as exc:
            self.complete(str(exc))
        else:
            self.complete()
