"""로봇같은 랜덤 움직임 액션 (Robot-like Random Movement)

12관절(양팔) 모두 랜덤 각도로 500ms 동안 1회 움직이는 동작.
"""

import random
from typing import Optional
from .action_base import ActionBase


class ActionRobotLike(ActionBase):
    """12관절 전체를 랜덤 각도로 500ms 동안 움직이는 1회성 동작."""

    def run(self, cancel_event=None) -> str:
        """로봇같은 랜덤 움직임 실행.

        Returns:
            "robot_like_completed" 또는 "robot_like_cancelled"
        """
        try:
            if cancel_event is not None and cancel_event.is_set():
                return "robot_like_cancelled"

            # 각 관절에 랜덤 각도 생성 (0-180도)
            random_angles = [random.randint(0, 180) for _ in range(6)]

            # 500ms 동안 움직임
            move_time_ms = 500

            self.write6_reliable(random_angles, move_time_ms)

            # 움직임 완료 대기
            if not self.sleep_interruptible(move_time_ms / 1000.0, cancel_event):
                return "robot_like_cancelled"

            return "robot_like_completed"

        except Exception as e:
            return f"error:{e}"
