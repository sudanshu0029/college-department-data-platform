from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application and infrastructure settings loaded from environment variables or .env file.
    """

    # General Application Settings
    APP_NAME: str = "College Departmental Data Platform"
    APP_ENV: str = "development"
    DEBUG: bool = True
    PORT: int = 8000
    HOST: str = "127.0.0.1"

    # PostgreSQL Database Connection Settings
    DATABASE_HOST: str = "localhost"
    DATABASE_PORT: int = 5432
    DATABASE_NAME: str = "cddp"
    DATABASE_USER: str = "postgres"
    DATABASE_PASSWORD: str = "postgres"
    ANALYTICS_SCHEMA: str = "cddp_analytics"

    # JWT Authentication & Cryptographic Settings
    JWT_SECRET_KEY: str = "cddp-development-secret-key-at-least-32-chars-long-for-hs256"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # S3 / MinIO Object Storage Configuration
    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET: str = "cddp-submissions"
    S3_REGION: str = "us-east-1"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def DATABASE_URL(self) -> str:
        """
        Dynamically constructs the PostgreSQL connection string from loaded environment credentials.
        Never hard-codes passwords into source code.
        """
        return (
            f"postgresql+psycopg2://{self.DATABASE_USER}:{self.DATABASE_PASSWORD}"
            f"@{self.DATABASE_HOST}:{self.DATABASE_PORT}/{self.DATABASE_NAME}"
        )


# Global settings singleton
settings = Settings()
