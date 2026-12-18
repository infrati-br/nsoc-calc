import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    cf_account: str    # id da conta Cloudflare
    d1_db: str         # id do banco D1 calc-noc-soc
    cf_token: str      # API token com permissao D1: Edit

    @classmethod
    def from_env(cls) -> "Config":
        e = os.environ.get
        return cls(
            cf_account=e("CF_ACCOUNT_ID", ""),
            d1_db=e("CF_D1_DATABASE_ID", ""),
            cf_token=e("CF_API_TOKEN", ""),
        )
