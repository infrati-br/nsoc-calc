import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    cf_account: str    # id da conta Cloudflare
    d1_db: str         # id do banco D1 calc-noc-soc
    cf_token: str      # API token com permissao D1: Edit
    cf_access_team: str = ""   # dominio do time no Access, ex.: infrati.cloudflareaccess.com
    cf_access_aud: str = ""    # AUD da aplicacao no Access; sem ele o token nao e validado

    @classmethod
    def from_env(cls) -> "Config":
        e = os.environ.get
        return cls(
            cf_account=e("CF_ACCOUNT_ID", ""),
            d1_db=e("CF_D1_DATABASE_ID", ""),
            cf_token=e("CF_API_TOKEN", ""),
            cf_access_team=e("CF_ACCESS_TEAM_DOMAIN", ""),
            cf_access_aud=e("CF_ACCESS_AUD", ""),
        )
