"""Foundation datastores: Redis (cases, rate limits), MinIO (return photos), demo commerce data.
Both fall back to in-memory versions when REDIS_URL / MINIO_ENDPOINT are unset (tests, laptops)."""
from __future__ import annotations

import io
import json
import os
import time

ORDERS = {
    "ORD-1": {"customer_id": "CUS-GOOD", "sku": "SHOE-RED-9", "title": "Red running shoes, size 9",
              "category": "footwear", "price": 3499, "delivered_days_ago": 4},
    "ORD-2": {"customer_id": "CUS-SERIAL", "sku": "DRESS-BLK-M", "title": "Black party dress, M",
              "category": "apparel", "price": 5999, "delivered_days_ago": 6},
    "ORD-3": {"customer_id": "CUS-NEW", "sku": "PHONE-X1", "title": "X1 smartphone 128GB",
              "category": "electronics", "price": 42999, "delivered_days_ago": 2},
    "ORD-4": {"customer_id": "CUS-GOOD", "sku": "TSHIRT-WHT-L", "title": "White cotton T-shirt, L",
              "category": "apparel", "price": 799, "delivered_days_ago": 3},
}
CUSTOMERS = {
    "CUS-GOOD": {"email": "good@example.com", "account_age_days": 900, "orders_90d": 6, "returns_90d": 0, "prior_appeals": 0},
    "CUS-SERIAL": {"email": "serial@example.com", "account_age_days": 120, "orders_90d": 9, "returns_90d": 7, "prior_appeals": 2},
    "CUS-NEW": {"email": "new@example.com", "account_age_days": 3, "orders_90d": 1, "returns_90d": 0, "prior_appeals": 0},
}


class CaseStore:
    def __init__(self):
        self.r = None
        if os.getenv("REDIS_URL"):
            import redis
            self.r = redis.Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
        self.mem: dict[str, str] = {}

    def save(self, case: dict):
        case["updated_at"] = time.time()
        data = json.dumps(case, default=str)
        if self.r:
            self.r.set(f"case:{case['id']}", data)
            self.r.sadd(f"status:{case['status']}", case["id"])
        else:
            self.mem[case["id"]] = data

    def get(self, cid: str) -> dict | None:
        raw = self.r.get(f"case:{cid}") if self.r else self.mem.get(cid)
        return json.loads(raw) if raw else None

    def all(self) -> list[dict]:
        if self.r:
            return [json.loads(self.r.get(k)) for k in self.r.scan_iter("case:*")]
        return [json.loads(v) for v in self.mem.values()]

    def rate_limited(self, customer_id: str, limit: int = 5, window: int = 3600) -> bool:
        if not self.r:
            return False
        key = f"rl:{customer_id}"
        n = self.r.incr(key)
        if n == 1:
            self.r.expire(key, window)
        return n > limit


class PhotoStore:
    def __init__(self, bucket: str = "return-photos"):
        self.bucket, self.mem, self.client = bucket, {}, None
        if os.getenv("MINIO_ENDPOINT"):
            from minio import Minio
            self.client = Minio(os.environ["MINIO_ENDPOINT"], access_key=os.environ["MINIO_ACCESS_KEY"],
                                secret_key=os.environ["MINIO_SECRET_KEY"], secure=False)
            if not self.client.bucket_exists(bucket):
                self.client.make_bucket(bucket)

    def put(self, key: str, data: bytes, content_type: str = "image/jpeg") -> str:
        if self.client:
            self.client.put_object(self.bucket, key, io.BytesIO(data), len(data), content_type=content_type)
        else:
            self.mem[key] = data
        return key

    def get(self, key: str) -> bytes:
        if self.client:
            return self.client.get_object(self.bucket, key).read()
        return self.mem[key]
