import json
import requests
from datetime import datetime, timezone


class ArweaveUploader:
    """
    Upload MCMCScreen manifests to Arweave for permanent archiving.
    """

    GATEWAY = "https://ar-io.dev"

    def __init__(self, wallet_path=None):
        self.wallet_path = wallet_path
        self.wallet = None
        if wallet_path:
            with open(wallet_path, "r") as f:
                self.wallet = json.load(f)

    def upload(self, manifest: dict) -> dict:
        """
        Upload a manifest dict to Arweave.

        Parameters
        ----------
        manifest : dict
            Output from MCMCScreener.to_manifest()

        Returns
        -------
        dict with tx_id and gateway_url
        """
        if self.wallet is None:
            return self._mock_upload(manifest)

        data = json.dumps(manifest, indent=2).encode("utf-8")

        headers = {
            "Content-Type": "application/json",
            "X-Tag-App": "mcmcscreen",
            "X-Tag-Version": "0.1.0",
            "X-Tag-Compound": manifest.get("compound_id", "unknown"),
            "X-Tag-Timestamp": datetime.now(timezone.utc).isoformat(),
        }

        try:
            resp = requests.post(
                "https://arweave.net/tx",
                data=data,
                headers=headers,
                timeout=30,
            )
            resp.raise_for_status()
            tx_id = resp.json().get("id", "pending")
            return {
                "tx_id": tx_id,
                "gateway_url": f"{self.GATEWAY}/{tx_id}",
                "status": "uploaded",
            }
        except Exception as e:
            return {
                "tx_id": None,
                "gateway_url": None,
                "status": f"error: {str(e)}",
            }

    def _mock_upload(self, manifest: dict) -> dict:
        """Mock upload for testing without a wallet."""
        mock_tx = "MOCK_TX_" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        return {
            "tx_id": mock_tx,
            "gateway_url": f"{self.GATEWAY}/{mock_tx}",
            "status": "mock",
            "manifest": manifest,
        }

    def verify(self, tx_id: str) -> bool:
        """Check if a TX is confirmed on Arweave."""
        try:
            resp = requests.get(f"{self.GATEWAY}/{tx_id}", timeout=10)
            return resp.status_code == 200
        except Exception:
            return False
