import certifi
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
import streamlit as st


def get_engine():
    """Build the MySQL connection from .streamlit/secrets.toml (local) or the app's Secrets (cloud)."""
    cfg = st.secrets["mysql"]
    url = URL.create(
        "mysql+pymysql",
        username=cfg["user"],
        password=cfg["password"],
        host=cfg["host"],
        port=int(cfg.get("port", 3306)),
        database=cfg["database"],
    )
    connect_args = {}
    if cfg.get("ssl", False):  # cloud databases (TiDB Cloud etc.) need an encrypted connection
        connect_args = {
            "ssl_ca": cfg.get("ssl_ca", certifi.where()),
            "ssl_verify_cert": True,
            "ssl_verify_identity": True,
        }
    return create_engine(url, connect_args=connect_args, pool_pre_ping=True, pool_recycle=280)
