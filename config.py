"""
Configuration settings for the Advanced RAG POC application.
Loads settings from environment variables or .env file.
"""

# pyrefly: ignore [missing-import]
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Database Settings (SQL Server 2022 via pyodbc)
    SQL_SERVER_HOST: str = r".\SQLEXPRESS"
    SQL_SERVER_DB: str = "AdvRAG_DB"
    SQL_SERVER_USER: str = "sa"
    SQL_SERVER_PASSWORD: str = "YourStrongPassword123!"
    USE_WINDOWS_AUTH: bool = True
    SQL_SERVER_DRIVER: str = "ODBC Driver 18 for SQL Server"

    # Read-only login settings for NL2SQL path safety
    SQL_SERVER_READONLY_USER: str = "rag_readonly"
    SQL_SERVER_READONLY_PASSWORD: str = "ReadOnlyPassword123!"

    # Groq LLM Settings
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    LLM_REASONING_EFFORT: str = "medium"

    # Embedding & Vector Store Settings
    EMBEDDING_MODEL_NAME: str = "BAAI/bge-base-en-v1.5"
    CHROMA_PERSIST_DIRECTORY: str = "./data/chroma_db"
    CHROMA_COLLECTION_NAME: str = "product_descriptions"

    # Speech-to-Text Settings
    WHISPER_MODEL_SIZE: str = "small"
    WHISPER_DEVICE: str = "cpu"
    WHISPER_COMPUTE_TYPE: str = "int8"

    # Application Settings
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def database_url(self) -> str:
        """Standard SQLAlchemy connection string for SQL Server pyodbc."""
        driver_str = self.SQL_SERVER_DRIVER.replace(' ', '+')
        if self.USE_WINDOWS_AUTH:
            return (
                f"mssql+pyodbc://@{self.SQL_SERVER_HOST}/{self.SQL_SERVER_DB}"
                f"?driver={driver_str}&Trusted_Connection=yes&TrustServerCertificate=yes"
            )
        return (
            f"mssql+pyodbc://{self.SQL_SERVER_USER}:{self.SQL_SERVER_PASSWORD}"
            f"@{self.SQL_SERVER_HOST}/{self.SQL_SERVER_DB}"
            f"?driver={driver_str}&TrustServerCertificate=yes"
        )

    @property
    def readonly_database_url(self) -> str:
        """Read-only SQLAlchemy connection string for NL2SQL path."""
        driver_str = self.SQL_SERVER_DRIVER.replace(' ', '+')
        if self.USE_WINDOWS_AUTH:
            return self.database_url
        return (
            f"mssql+pyodbc://{self.SQL_SERVER_READONLY_USER}:{self.SQL_SERVER_READONLY_PASSWORD}"
            f"@{self.SQL_SERVER_HOST}/{self.SQL_SERVER_DB}"
            f"?driver={driver_str}&TrustServerCertificate=yes"
        )


settings = Settings()
