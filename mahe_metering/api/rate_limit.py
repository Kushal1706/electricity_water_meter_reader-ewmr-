from collections import defaultdict, deque
from math import ceil
from threading import Lock
from time import monotonic


class LoginRateLimiter:
    """Per-process sliding-window limiter for failed username/password logins."""

    def __init__(
        self,
        *,
        username_attempts: int = 8,
        ip_attempts: int = 120,
        window_seconds: int = 300,
        max_keys: int = 20_000,
    ) -> None:
        self.username_attempts = username_attempts
        self.ip_attempts = ip_attempts
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._by_ip_and_username: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._by_ip: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _prune(self, bucket: deque[float], now: float) -> None:
        while bucket and now - bucket[0] >= self.window_seconds:
            bucket.popleft()

    def retry_after(self, ip: str, username: str) -> int | None:
        key = (ip, username.casefold().strip())
        now = monotonic()
        with self._lock:
            user_bucket = self._by_ip_and_username[key]
            ip_bucket = self._by_ip[ip]
            self._prune(user_bucket, now)
            self._prune(ip_bucket, now)
            if not user_bucket:
                self._by_ip_and_username.pop(key, None)
            if not ip_bucket:
                self._by_ip.pop(ip, None)
            if len(user_bucket) >= self.username_attempts:
                return max(1, ceil(self.window_seconds - (now - user_bucket[0])))
            if len(ip_bucket) >= self.ip_attempts:
                return max(1, ceil(self.window_seconds - (now - ip_bucket[0])))
            return None

    def record_failure(self, ip: str, username: str) -> None:
        now = monotonic()
        key = (ip, username.casefold().strip())
        with self._lock:
            self._by_ip_and_username[key].append(now)
            self._by_ip[ip].append(now)
            if len(self._by_ip_and_username) > self.max_keys:
                self._prune_all(now)

    def clear(self) -> None:
        with self._lock:
            self._by_ip_and_username.clear()
            self._by_ip.clear()

    def clear_username(self, ip: str, username: str) -> None:
        with self._lock:
            self._by_ip_and_username.pop((ip, username.casefold().strip()), None)

    def _prune_all(self, now: float) -> None:
        expired_keys = []
        for key, bucket in self._by_ip_and_username.items():
            self._prune(bucket, now)
            if not bucket:
                expired_keys.append(key)
        for key in expired_keys:
            self._by_ip_and_username.pop(key, None)
        for ip, bucket in list(self._by_ip.items()):
            self._prune(bucket, now)
            if not bucket:
                self._by_ip.pop(ip, None)
        while len(self._by_ip_and_username) > self.max_keys:
            oldest_key = min(
                self._by_ip_and_username,
                key=lambda key: self._by_ip_and_username[key][0]
                if self._by_ip_and_username[key]
                else now,
            )
            self._by_ip_and_username.pop(oldest_key, None)


login_rate_limiter = LoginRateLimiter()
