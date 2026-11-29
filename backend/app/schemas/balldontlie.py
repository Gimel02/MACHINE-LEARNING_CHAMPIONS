from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PartidoAPI(BaseModel):

    model_config = ConfigDict(extra="allow")

    id: int = Field(gt=0)
    season: int
    date: datetime
    name: str
    home_team_id: int = Field(gt=0)
    away_team_id: int = Field(gt=0)
    status_state: str

    home_score: int | None = None
    away_score: int | None = None


class MetadataAPI(BaseModel):

    next_cursor: int | None = None
    per_page: int | None = None


class RespuestaPartidosAPI(BaseModel):

    data: list[PartidoAPI]
    meta: MetadataAPI = Field(
        default_factory=MetadataAPI
    )