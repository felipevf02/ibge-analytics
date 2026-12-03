from sqlalchemy import Engine, create_engine

from ibge_analytics.config import get_settings


def get_engine() -> Engine:
    url = get_settings().database_url
    if not url:
        raise RuntimeError("DATABASE_URL não configurada. Copie .env.example para .env e ajuste.")
    return create_engine(url, pool_pre_ping=True)
