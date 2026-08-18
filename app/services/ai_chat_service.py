from app import ai_chat
from app.core.contracts import ServiceRequest, ServiceResponse


class AIChatService:
    name = "ai_chat"
    commands = ("ถาม", "ai")

    def can_handle(self, request: ServiceRequest) -> bool:
        text = request.text.strip().lower()
        return text.startswith("ถาม ") or text.startswith("ai ")

    def handle(self, request: ServiceRequest) -> ServiceResponse:
        question = request.text.strip().split(" ", 1)[1].strip()
        result = ai_chat.ask(question, conversation_id=request.chat_id)
        return ServiceResponse(
            True,
            self.name,
            result["answer"],
            metadata={"provider": result["provider"], "model": result["model"]},
        )

    def health_check(self) -> bool:
        return ai_chat.is_configured()
