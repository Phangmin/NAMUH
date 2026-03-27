import time
import threading
from .action_base import ActionBase


class ActionHandShake(ActionBase):
    """악수 동작: 오른팔은 손을 내밀고 흔들기, 왼팔은 배꼽 위치에서 대기"""

    def __init__(self, arm_device, robot_id, arm_lock, config, send_callback):
        super().__init__(arm_device, robot_id, arm_lock, config, send_callback)

    def run(self, cancel_event: threading.Event):
        if self.robot_id == "robot_left":
            return self._run_left_belly(cancel_event)
        else:
            return self._run_right_shake(cancel_event)

    def _move_joints(self, angles, time_ms):
        """관절을 지정된 각도로 이동"""
        try:
            with self._arm_lock:
                self.arm.Arm_serial_servo_write6_array(angles, time_ms)
        except Exception:
            pass

    def _run_right_shake(self, cancel_event: threading.Event):
        """오른팔: 손을 천천히 내밀고 위아래로 흔들기"""
        # 1. 손을 천천히 내민다
        # S1: 53 S2: 17 S3: 61 S4: 80 S5: 90 S6: 90
        if cancel_event.is_set():
            return "cancelled"
        self._move_joints([53, 17, 61, 80, 90, 90], 700)
        time.sleep(0.7)

        # 2. 대기 (약 2초)
        if cancel_event.wait(timeout=2.0):
            return "cancelled"

        # 3. 손을 위아래로 왕복 3번 흔든다
        # S1: 60 <-> 45 반복 (400ms)
        for _ in range(3):
            if cancel_event.is_set():
                return "cancelled"

            # S1: 60으로 이동
            self._move_joints([60, 17, 61, 80, 90, 90], 400)
            time.sleep(0.4)

            if cancel_event.is_set():
                return "cancelled"

            # S1: 45로 이동
            self._move_joints([45, 17, 61, 80, 90, 90], 400)
            time.sleep(0.4)

        # 4. 뉴트럴 포즈로 복귀
        if cancel_event.is_set():
            return "cancelled"
        neutral = self.neutral_pose()
        self._move_joints(neutral, 1000)
        time.sleep(1.0)

        return "completed"

    def _run_left_belly(self, cancel_event: threading.Event):
        """왼팔: 손을 배꼽 위치에 유지"""
        # 1. 배꼽 위치 1
        # S1: 137 S2: 13 S3: 66 S4: 76 S5: 90 S6: 95
        if cancel_event.is_set():
            return "cancelled"
        self.write6_reliable([137, 13, 66, 76, 90, 95], 1000)
        time.sleep(0.8)

        # 2. 배꼽 위치 2 (약간 변형) - 오버랩으로 자연스럽게 이어짐
        # S1: 142 S2: 7 S3: 55 S4: 53 S5: 126 S6: 162
        if cancel_event.is_set():
            return "cancelled"
        if not self.write6_with_overlap(
            [142, 7, 55, 53, 126, 162], 800, 200, cancel_event
        ):
            return "cancelled"

        # 3. 오른팔 동작이 완료될 때까지 대기 (약 3.5초)
        if cancel_event.wait(timeout=3.5):
            return "cancelled"

        # 4. 뉴트럴 포즈로 복귀
        if cancel_event.is_set():
            return "cancelled"
        neutral = self.neutral_pose()
        self.write6_reliable(neutral, 1000)
        time.sleep(1.0)

        return "completed"
