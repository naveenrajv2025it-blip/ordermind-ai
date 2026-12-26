from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from languages import LanguageCode


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True,
                              str_min_length=1, allow_inf_nan=False)


class ParseOrderRequest(StrictModel):
    text: str = Field(min_length=1, max_length=2000)
    language_code: LanguageCode | None = None


class SpeakRequest(StrictModel):
    text: str = Field(min_length=1, max_length=1000)
    language_code: LanguageCode


class Transcription(StrictModel):
    transcript: str = Field(min_length=0)
    language_code: str | None


class OrderItem(StrictModel):
    product_name: str | None
    quantity: float | None = Field(gt=0)
    unit: str | None
    instructions: str | None


class CustomerDetails(StrictModel):
    name: str | None
    phone: str | None
    email: str | None


class DeliveryDetails(StrictModel):
    method: Literal["delivery", "pickup"] | None
    address: str | None
    date: str | None
    time: str | None
    instructions: str | None


class ParsedOrder(StrictModel):
    items: list[OrderItem]
    customer: CustomerDetails
    delivery: DeliveryDetails
    special_instructions: list[str]
    needs_clarification: bool
    clarification_questions: list[str]

    @model_validator(mode="after")
    def ensure_essential_clarifications(self):
        questions = self.clarification_questions
        if questions:
            self.clarification_questions = list(dict.fromkeys(questions))
            self.needs_clarification = True
            return self
        if not self.items:
            questions.append("Which bakery products would you like to order?")
        for item in self.items:
            if not item.product_name:
                questions.append("Which product would you like?")
            if item.quantity is None:
                questions.append(f"What quantity is required for {item.product_name or 'this item'}?")
        if self.delivery.method == "delivery" and not self.delivery.address:
            questions.append("What is the delivery address?")
        if self.needs_clarification and not questions:
            questions.append("Please clarify the order details before confirming.")
        self.clarification_questions = list(dict.fromkeys(questions))
        self.needs_clarification = bool(self.clarification_questions)
        return self
