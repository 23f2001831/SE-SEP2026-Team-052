from pydantic import BaseModel


class RequestChangesIn(BaseModel):
    comment: str


class CommentIn(BaseModel):
    body: str
