"""Pre-start alertness password test (6–8 chars, 15-second timeout)."""
import random
import string
import time


class PasswordTest:
    DEFAULT_TIMEOUT = 17   # seconds

    def __init__(self, length_range: tuple = (6, 8), max_attempts: int = 3,
                 timeout_sec: float = DEFAULT_TIMEOUT):
        self.length_range  = length_range
        self.max_attempts  = max_attempts
        self.timeout_sec   = timeout_sec
        self.password: str = ""
        self.result: str   = "PENDING"
        self.attempts: int = 0
        self._gen_time: float = 0.0

    def generate(self) -> str:
        length = random.randint(*self.length_range)
        chars  = string.ascii_letters + string.digits
        self.password  = "".join(random.choices(chars, k=length))
        self.result    = "PENDING"
        self.attempts  = 0
        self._gen_time = time.time()
        return self.password

    def validate(self, user_input: str) -> str:
        # Timeout check
        if self.is_timed_out():
            self.result = "FAIL"
            return "FAIL"
        self.attempts += 1
        if user_input.strip() == self.password:
            self.result = "PASS"
        elif self.attempts >= self.max_attempts:
            self.result = "FAIL"
        else:
            self.result = "RETRY"
        return self.result

    def is_timed_out(self) -> bool:
        if self._gen_time == 0:
            return False
        return (time.time() - self._gen_time) > self.timeout_sec

    def seconds_remaining(self) -> float:
        if self._gen_time == 0:
            return self.timeout_sec
        return max(0.0, self.timeout_sec - (time.time() - self._gen_time))

    def remaining_attempts(self) -> int:
        return max(0, self.max_attempts - self.attempts)

    def is_done(self) -> bool:
        return self.result in ("PASS", "FAIL")

    def get_result(self) -> str:
        return self.result

    def reset(self):
        self.password = ""
        self.result   = "PENDING"
        self.attempts = 0
        self._gen_time = 0.0
