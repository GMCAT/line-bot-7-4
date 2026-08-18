from app.core.contracts import ServiceRequest, ServiceResponse


class SubscriptionService:
    name = "subscriptions"
    commands = (
        "ติดตาม",
        "เลิกติดตาม",
        "รายการติดตาม",
        "เปิดข่าวประจำวัน",
        "ปิดข่าวประจำวัน",
    )

    def __init__(self, repository=None):
        if repository is None:
            from app import storage as repository
        self.repository = repository

    def can_handle(self, request: ServiceRequest) -> bool:
        text = request.text.strip()
        return (
            text == "ติดตาม"
            or text.startswith("ติดตาม ")
            or text == "เลิกติดตาม"
            or text.startswith("เลิกติดตาม ")
            or text in ("รายการติดตาม", "เปิดข่าวประจำวัน", "ปิดข่าวประจำวัน")
        )

    def handle(self, request: ServiceRequest) -> ServiceResponse:
        text = request.text.strip()

        if text == "รายการติดตาม":
            topics = self.repository.list_topics(request.chat_id)
            if not topics:
                message = "ยังไม่มีหัวข้อที่ติดตามอยู่ครับ พิมพ์ \"ติดตาม <หัวข้อ>\" เพื่อเพิ่มได้เลย"
            else:
                message = "📋 รายการที่ติดตามอยู่:\n" + "\n".join(f"• {topic}" for topic in topics)
            return ServiceResponse(True, self.name, message)

        if text == "เปิดข่าวประจำวัน":
            self.repository.set_daily_subscription(request.chat_id, True)
            return ServiceResponse(
                True,
                self.name,
                "เปิดสรุปข่าวประจำวันแล้วครับ จะส่งให้ตามเวลาที่ตั้งไว้ทุกวัน",
            )

        if text == "ปิดข่าวประจำวัน":
            self.repository.set_daily_subscription(request.chat_id, False)
            return ServiceResponse(True, self.name, "ปิดสรุปข่าวประจำวันแล้วครับ")

        if text == "ติดตาม" or text == "เลิกติดตาม":
            return ServiceResponse(
                False,
                self.name,
                f"กรุณาระบุหัวข้อครับ เช่น \"{'ติดตาม' if text == 'ติดตาม' else 'เลิกติดตาม'} ราคาน้ำมัน\"",
                error_code="INVALID_ARGUMENT",
            )

        if text.startswith("เลิกติดตาม "):
            topic = text.split(" ", 1)[1].strip()
            if not topic:
                return ServiceResponse(False, self.name, "กรุณาระบุหัวข้อที่ต้องการเลิกติดตามครับ", error_code="INVALID_ARGUMENT")
            removed = self.repository.remove_topic(request.chat_id, topic)
            message = (
                f"เอา \"{topic}\" ออกจากรายการติดตามแล้วครับ"
                if removed
                else f"ไม่พบ \"{topic}\" ในรายการติดตามครับ"
            )
            return ServiceResponse(True, self.name, message)

        topic = text.split(" ", 1)[1].strip()
        if not topic:
            return ServiceResponse(False, self.name, "กรุณาระบุหัวข้อที่ต้องการติดตามครับ", error_code="INVALID_ARGUMENT")
        added = self.repository.add_topic(request.chat_id, topic)
        self.repository.set_daily_subscription(request.chat_id, True)
        message = (
            f"เพิ่ม \"{topic}\" เข้ารายการติดตามแล้ว จะรายงานให้ทุกวันครับ"
            if added
            else f"\"{topic}\" อยู่ในรายการติดตามอยู่แล้วครับ"
        )
        return ServiceResponse(True, self.name, message)

    def health_check(self) -> bool:
        return True
