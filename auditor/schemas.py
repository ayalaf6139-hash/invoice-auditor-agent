from typing import Optional

from pydantic import BaseModel, Field


class BasicLineItem(BaseModel):
    qty: Optional[float] = None
    product: str = ""
    unit_price: Optional[float] = None
    line_total: Optional[float] = None
    unclear: bool = False


class BasicInvoice(BaseModel):
    business: Optional[str] = None
    invoice_number: Optional[str] = None
    date: Optional[str] = None
    items: list[BasicLineItem] = Field(default_factory=list)
    subtotal: Optional[float] = None
    discount: Optional[float] = None
    vat_rate: Optional[float] = None
    vat: Optional[float] = None
    grand_total: Optional[float] = None


class LineItem(BaseModel):
    qty: Optional[float] = Field(None, description="Quantity exactly as written")
    product: str = Field("", description="Product name exactly as written")
    unit_price: Optional[float] = Field(None, description="Unit price exactly as written")
    line_total: Optional[float] = Field(None, description="Line total exactly as written, even if it is mathematically wrong")
    unclear: bool = Field(False, description="True if any part of this line was hard to read")


class InvoiceExtraction(BaseModel):
    business: Optional[str] = None
    invoice_number: Optional[str] = None
    date: Optional[str] = None
    items: list[LineItem] = Field(default_factory=list)
    subtotal: Optional[float] = Field(None, description="Written sum before VAT, exactly as written")
    discount: Optional[float] = None
    vat_rate: Optional[float] = None
    vat: Optional[float] = Field(None, description="Written VAT amount, exactly as written")
    grand_total: Optional[float] = Field(None, description="Written total to pay, exactly as written")


def schema_for(version: str):
    return BasicInvoice if version == "v1" else InvoiceExtraction
