from pydantic import BaseModel, ConfigDict


class CategoryResponse(BaseModel):
    id: int
    name: str
    slug: str
    short_label: str
    type: str

    model_config = ConfigDict(from_attributes=True)
