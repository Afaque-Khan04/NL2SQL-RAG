"""
Configuration settings for the Advanced RAG System (SQL-based) application.
Loads settings from environment variables or .env file.
"""

# pyrefly: ignore [missing-import]
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Database Settings (SQL Server 2022 via pyodbc)
    SQL_SERVER_HOST: str = r".\SQLEXPRESS"
    SQL_SERVER_DB: str = "AdventureWorks2022"
    SQL_SERVER_USER: str = "sa"
    SQL_SERVER_PASSWORD: str = "YourStrongPassword123!"
    USE_WINDOWS_AUTH: bool = True
    SQL_SERVER_DRIVER: str = "ODBC Driver 18 for SQL Server"

    # Read-only login settings for NL2SQL path safety
    SQL_SERVER_READONLY_USER: str = "rag_readonly"
    SQL_SERVER_READONLY_PASSWORD: str = "ReadOnlyPassword123!"

    # Multi-Provider LLM Settings
    LLM_PROVIDER: str = "groq"  # Options: groq, openrouter, nvidia_nim, openai, custom_openai
    LLM_MODEL: str = "openai/gpt-oss-120b"
    LLM_REASONING_EFFORT: str = "medium"
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = ""

    # Provider-Specific API Key Fallbacks
    GROQ_API_KEY: str = ""
    OPENROUTER_API_KEY: str = ""
    NVIDIA_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    GOOGLE_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    NVIDIA_MODEL: str = "minimaxai/minimax-m3"
    NVIDIA_URL: str = "https://integrate.api.nvidia.com/v1"
    OPENROUTER_MODEL: str = "nvidia/nemotron-3-ultra-550b-a55b:free"
    OPENROUTER_URL: str = "https://openrouter.ai/api/v1"
    GEMINI_MODEL: str = "gemini-3.7-flash"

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
    API_PORT: int = 8100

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

    @property
    def effective_llm_api_key(self) -> str:
        """Resolve API key based on LLM_PROVIDER or LLM_API_KEY override."""
        if self.LLM_API_KEY:
            return self.LLM_API_KEY

        provider = self.LLM_PROVIDER.lower()
        if provider == "groq":
            return self.GROQ_API_KEY or self.LLM_API_KEY
        elif provider == "openrouter":
            return self.OPENROUTER_API_KEY
        elif provider == "nvidia_nim":
            return self.NVIDIA_API_KEY
        elif provider == "openai":
            return self.OPENAI_API_KEY
        return self.LLM_API_KEY or "placeholder_key"


settings = Settings()
