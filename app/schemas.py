from decimal import Decimal
from pydantic import BaseModel, Field, field_validator

class CustomerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    village: str = Field(default="", max_length=100)
    phone: str = Field(default="", max_length=20)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Customer name cannot be blank")
        return value

class LedgerEntryCreate(BaseModel):
    customer_name: str = Field(min_length=1, max_length=100)
    amount_rupees: Decimal = Field(gt=0, le=1000000, max_digits=10, decimal_places=2)
    entry_type: str = Field(pattern="^(credit|payment)$")
    note: str = Field(default="", max_length=250)

class CommandRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)

class ConfirmEntryRequest(BaseModel):
    customer_name: str = Field(min_length=1, max_length=100)
    amount_rupees: Decimal = Field(gt=0, le=1000000, max_digits=10, decimal_places=2)
    entry_type: str = Field(pattern="^(credit|payment)$")
    note: str = Field(default="", max_length=250)

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)

class MemoryCreate(BaseModel):
    category: str = Field(default="note", max_length=40)
    content: str = Field(min_length=1, max_length=2000)
