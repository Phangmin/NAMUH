import time
import random
import threading
from .action_base import ActionBase


class ActionHelloMini(ActionBase):
    def __init__(self, arm_device, robot_id, arm_lock, config, send_callback):
        super().__init__(arm_device, robot_id, arm_lock, config, send_callback)

    def run(self, cancel_event: threading.Event):
        if self.robot_id == "robot_left":
            return self._run_left_idle(cancel_event)
        else:
            return self._run_right_wave(cancel_event)

    def _move_joints(self, angles, time_ms):
        """관절을 지정된 각도로 이동"""
        try:
            with self._arm_lock:
                self.arm.Arm_serial_servo_write6_array(angles, time_ms)
        except Exception:
            pass

    def _run_right_wave(self, cancel_event: threading.Event):
        # 1. 준비 동작 1
        # S1: 65 S2: 113 S3: 0 S4: 80 S5: 89 S6: 88
        if cancel_event.is_set():
            return "cancelled"
        self._move_joints([65, 113, 0, 80, 89, 88], 700)
        time.sleep(0.5)

        # 2. 준비 동작 2 (팔 올리기)
        # S1: 180 S2: 153 S3: 2 S4: 53 S5: 181 S6: 104
        if cancel_event.is_set():
            return "cancelled"
        self._move_joints([180, 153, 2, 53, 181, 104], 800)
        time.sleep(0.5)

        # 3. 흔들기 (왕복 4회)
        # Wave A: S1: 180 S2: 115 S3: 0 S4: 38 S5: 181 S6: 104 (머리 쪽)
        # Wave B: S1: 180 S2: 127 S3: 14 S4: 92 S5: 181 S6: 104 (바깥 쪽)
        for _ in range(4):
            if cancel_event.is_set():
                return "cancelled"

            # Randomize A
            s2_a = 115 + random.randint(-5, 5)
            s4_a = 38 + random.randint(-5, 5)
            s6_a = 104 + random.randint(-10, 10)
            self._move_joints([180, s2_a, 0, s4_a, 181, s6_a], 400)
            time.sleep(0.3)

            if cancel_event.is_set():
                return "cancelled"

            # Randomize B
            s2_b = 127 + random.randint(-5, 5)
            s4_b = 92 + random.randint(-5, 5)
            s6_b = 104 + random.randint(-10, 10)
            self._move_joints([180, s2_b, 14, s4_b, 181, s6_b], 400)
            time.sleep(0.3)

        # 4. 종료 동작 1 (움츠리기 준비)
        # S1: 135 S2: 161 S3: 0 S4: 15 S5: 181 S6: 84
        if cancel_event.is_set():
            return "cancelled"
        self._move_joints([135, 161, 0, 15, 181, 84], 500)
        time.sleep(0.3)

        # 5. 종료 동작 2 (움츠린 채 돌리기)
        # S1: 37 S2: 140 S3: 0 S4: 37 S5: 90 S6: 98
        if cancel_event.is_set():
            return "cancelled"
        self._move_joints([37, 90, 15, 37, 90, 98], 600)
        time.sleep(0.6)

        # 6. 뉴트럴 포즈
        if cancel_event.is_set():
            return "cancelled"
        neutral = self.neutral_pose()
        self._move_joints(neutral, 1000)
        time.sleep(1.0)

        return "completed"

    def _run_left_idle(self, cancel_event: threading.Event):
        # 왼팔이 움직이는 동안(약 4~5초) 랜덤 움직임 수행
        start_time = time.time()
        duration = 5.0

        while time.time() - start_time < duration:
            if cancel_event.is_set():
                return "cancelled"

            # S1: 140~150
            s1 = random.randint(140, 150)
            # S2: 0~35
            s2 = random.randint(0, 35)
            # S3: 65~80
            s3 = random.randint(65, 80)
            # S4: 65~90
            s4 = random.randint(65, 90)
            # S5: 90~141
            s5 = random.randint(90, 141)
            # S6: Random (safe range)
            s6 = random.randint(80, 100)

            move_time = random.randint(800, 1200)
            self._move_joints([s1, s2, s3, s4, s5, s6], move_time)

            wait_s = move_time / 1000.0
            if cancel_event.wait(timeout=wait_s):
                return "cancelled"

        # 뉴트럴 포즈
        neutral = self.neutral_pose()
        self._move_joints(neutral, 1000)
        time.sleep(1.0)
        return "completed"
