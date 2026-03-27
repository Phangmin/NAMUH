import time
from typing import Optional
from .action_base import ActionBase


class ActionSalute(ActionBase):
    def __init__(
        self,
        arm_device,
        robot_id: Optional[str] = None,
        arm_lock=None,
        config: Optional[dict] = None,
        send_callback=None,
    ):
        super().__init__(
            arm_device,
            robot_id=robot_id,
            arm_lock=arm_lock,
            config=config,
            send_callback=send_callback,
        )

    def run(self, cancel_event=None) -> str:
        try:
            # 타이밍 설정
            salute_ms = int(self.config.get("salute_raise_ms", 300))
            hold_s = float(self.config.get("salute_hold_s", 5.0))
            return_ms = int(self.config.get("salute_return_ms", 300))
            overlap_ms = int(self.config.get("salute_overlap_ms", 0))

            # 경례 포즈 정의 (왼팔 기준)
            # 왼팔: S1=180, S2=0, S3=90, S4=90, S5=90, S6=90
            left_salute = [180, 0, 90, 90, 90, 90]

            # 오른팔 경례 포즈 (미러링 없이 직접 정의)
            # 오른팔: S1=156, S2=40, S3=9, S4=88, S5=84, S6=180
            right_salute = [156, 40, 9, 88, 84, 180]

            # 로봇별 포즈 선택
            if self.robot_id_lower == "robot_left":
                salute_pose = left_salute
            else:  # robot_right
                salute_pose = right_salute

            # 1) 경례 자세로 이동 (빠르게 300ms)
            # 백본 센터 이동은 ESP32에서 salute 명령 받으면 자동 처리
            if not self.write6_with_overlap(
                salute_pose, salute_ms, overlap_ms, cancel_event
            ):
                return "salute_cancelled"

            # 2) 경례 자세 유지 (5초)
            if not self.sleep_interruptible(hold_s, cancel_event):
                return "salute_cancelled"

            # 3) 뉴트럴 복귀 (300ms)
            if not self.return_to_neutral_and_notify(return_ms, cancel_event):
                return "salute_cancelled"

            return "salute_completed"
        except Exception as e:
            return f"error:{e}"
