import unittest

from app.core.contracts import ServiceRequest
from app.core.registry import ServiceRegistry
from app.services.subscription_service import SubscriptionService


def request(text):
    return ServiceRequest("default", "chat-1", "user-1", text)


class FakeStorage:
    def __init__(self):
        self.topics = []
        self.daily_enabled = False

    def list_topics(self, chat_id):
        return list(self.topics)

    def add_topic(self, chat_id, topic):
        if topic in self.topics:
            return False
        self.topics.append(topic)
        return True

    def remove_topic(self, chat_id, topic):
        if topic not in self.topics:
            return False
        self.topics.remove(topic)
        return True

    def set_daily_subscription(self, chat_id, enabled):
        self.daily_enabled = enabled


class SubscriptionServiceTests(unittest.TestCase):
    def setUp(self):
        self.storage = FakeStorage()
        self.service = SubscriptionService(repository=self.storage)

    def test_recognizes_subscription_commands(self):
        for text in ("ติดตาม AAPL", "เลิกติดตาม AAPL", "รายการติดตาม", "เปิดข่าวประจำวัน", "ปิดข่าวประจำวัน"):
            self.assertTrue(self.service.can_handle(request(text)))
        self.assertFalse(self.service.can_handle(request("ข่าว")))

    def test_add_topic_enables_daily_digest(self):
        response = self.service.handle(request("ติดตาม AAPL"))
        self.assertTrue(response.success)
        self.assertEqual(response.service, "subscriptions")
        self.assertEqual(self.storage.topics, ["AAPL"])
        self.assertTrue(self.storage.daily_enabled)

    def test_list_and_remove_topic(self):
        self.storage.topics = ["ราคาน้ำมัน"]
        listed = self.service.handle(request("รายการติดตาม"))
        self.assertIn("ราคาน้ำมัน", listed.message)
        removed = self.service.handle(request("เลิกติดตาม ราคาน้ำมัน"))
        self.assertTrue(removed.success)
        self.assertEqual(self.storage.topics, [])

    def test_open_and_close_daily_digest(self):
        self.service.handle(request("เปิดข่าวประจำวัน"))
        self.assertTrue(self.storage.daily_enabled)
        self.service.handle(request("ปิดข่าวประจำวัน"))
        self.assertFalse(self.storage.daily_enabled)

    def test_requires_topic(self):
        response = self.service.handle(request("ติดตาม"))
        self.assertFalse(response.success)
        self.assertEqual(response.error_code, "INVALID_ARGUMENT")

    def test_disabled_service_does_not_mutate_storage_or_fall_back(self):
        registry = ServiceRegistry()
        registry.register(self.service)
        fallback_called = False

        def fallback(_request):
            nonlocal fallback_called
            fallback_called = True
            return "fallback"

        response = registry.dispatch(request("ติดตาม AAPL"), set(), fallback)
        self.assertEqual(response.error_code, "SERVICE_DISABLED")
        self.assertFalse(fallback_called)
        self.assertEqual(self.storage.topics, [])


if __name__ == "__main__":
    unittest.main()
