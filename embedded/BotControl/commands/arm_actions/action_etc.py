"""
기타 액션들 (looking_center, call_tori 등)
"""

import threading
import time
from typing import Optional


class ActionEtc:
    """기타 액션들을 처리하는 클래스."""

    def __init__(
        self,
        arm_device,
        robot_id: Optional[str] = None,
        arm_lock: Optional[threading.Lock] = None,
        config: Optional[dict] = None,
        send_callback=None,
    ):
        self.arm = arm_device
        self.robot_id = robot_id or "robot_left"
        self._arm_lock = arm_lock or threading.Lock()
        self.config = config or {}
        self._send_callback = send_callback

        # 설정 값 로드
        self.looking_center_angles = self.config.get(
            "looking_center_angles",
            {
                "robot_left": [90, 150, 20, 20, 90, 30],
                "robot_right": [90, 150, 20, 20, 90, 30],
            },
        )
        self.looking_center_ms = int(self.config.get("looking_center_ms", 1000))

        # 상태 관리
        self._is_looking_center = False

    def looking_center(self) -> str:
        """정면을 바라보는 자세로 이동합니다."""
        try:
            angles = self.looking_center_angles.get(
                self.robot_id, [90, 150, 20, 20, 90, 30]
            )

            with self._arm_lock:
                self.arm.Arm_serial_servo_write6_array(angles, self.looking_center_ms)

            self._is_looking_center = True

            if self._send_callback:
                self._send_callback(
                    {
                        "type": "result",
                        "robot_id": self.robot_id,
                        "command": "looking_center",
                        "status": "completed",
                    }
                )

            return "completed"

        except Exception as e:
            if self._send_callback:
                self._send_callback(
                    {
                        "type": "error",
                        "robot_id": self.robot_id,
                        "command": "looking_center",
                        "error": str(e),
                    }
                )
            return "error"

    def looking_center_end(self) -> str:
        """정면 바라보기를 종료합니다 (현재는 상태만 변경)."""
        self._is_looking_center = False

        if self._send_callback:
            self._send_callback(
                {
                    "type": "result",
                    "robot_id": self.robot_id,
                    "command": "looking_center_end",
                    "status": "completed",
                }
            )

        return "completed"

    def call_tori(self) -> str:
        """토리를 부르는 액션 (현재는 placeholder)."""
        try:
            # TODO: 실제 토리 부르기 액션 구현
            # 예: 손 흔들기, 소리 내기 등

            if self._send_callback:
                self._send_callback(
                    {
                        "type": "result",
                        "robot_id": self.robot_id,
                        "command": "call_tori",
                        "status": "completed",
                        "message": "call_tori action placeholder",
                    }
                )

            return "completed"

        except Exception as e:
            if self._send_callback:
                self._send_callback(
                    {
                        "type": "error",
                        "robot_id": self.robot_id,
                        "command": "call_tori",
                        "error": str(e),
                    }
                )
            return "error"

    def is_looking_center(self) -> bool:
        """현재 정면을 바라보고 있는지 확인합니다."""
        return self._is_looking_center
