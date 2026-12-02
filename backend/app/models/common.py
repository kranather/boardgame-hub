# Answers shared by several routers (F4-09)
from pydantic import BaseModel


class MessageResponse(BaseModel):
    """The answer of the endpoints that only confirm what they did."""
    message: str


class DeletedResponse(BaseModel):
    deleted: int


class ApiInfoResponse(BaseModel):
    message: str
    version: str


class HealthResponse(BaseModel):
    status: str
