import time
from typing import Optional, Dict, Any, List
from .action_base import ActionBase


class ActionTigerRoar(ActionBase):
    """어흥(호랑이가 잡아먹는 팔 동작) 제스처

    - 팔을 들어올린 후 빠르게 손을 벌리면서 팔을 돌립니다.
    - 손가락(S6)을 꿈틀거리는 동작을 수행합니다.
    """

    def __init__(
        self,
        arm_device,
        robot_id: Optional[str] = None,
        arm_lock=None,
        config: Optional[Dict[str, Any]] = None,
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
            # 백본에 허리 위치 명령 전송 (HYEWON_POSITION = 45도)
            if self._send_callback:
                try:
                    self._send_callback(
                        {
                            "type": "command",
                            "command": "set_joint",
                            "id": 3,
                            "angle": 45,  # HYEWON_POSITION
                            "time_ms": 1000,
                            "robot_id": "robot_backbone",
                            "who": "robot",
                        }
                    )
                except Exception:
                    pass

            # 1. 팔을 들어올린다 (왼팔 기준)
            # S1: 86 S2: 52 S3: 25 S4: 44 S5: 132 S6: 88 (3000~4000ms)
            left_raise = [86, 52, 25, 44, 132, 88]

            # 2. 빠른 속도로 손을 벌리면서 팔을 돌린다
            # S1: 45 S2: 36 S3: 37 S4: 57 S5: 167 S6: 4 (300ms)
            left_snap = [45, 36, 37, 57, 167, 4]

            # 3. S6 만 꿈틀 꿈틀
            left_wiggle_1 = [45, 36, 37, 57, 167, 90]
            left_wiggle_2 = [45, 36, 37, 57, 167, 4]

            # 로봇별 포즈 선택 (S1/S5 미러링)
            def pick_symmetric(left_pose: List[int]) -> List[int]:
                """S1/S5 미러링 적용"""
                return (
                    left_pose
                    if self.robot_id_lower == "robot_left"
                    else self.mirror_s1_s5(left_pose)
                )

            # 1단계: 팔을 들어올린다 (3.5초)
            if not self.write6_with_overlap(
                pick_symmetric(left_raise), 3500, 100, cancel_event
            ):
                return "tiger_roar_cancelled"

            # 2단계: 빠른 속도로 손을 벌리면서 팔을 돌린다 (300ms)
            if not self.write6_with_overlap(
                pick_symmetric(left_snap), 300, 50, cancel_event
            ):
                return "tiger_roar_cancelled"

            # 3단계: 잠시 대기 (2000ms)
            if not self.sleep_interruptible(2.0, cancel_event):
                return "tiger_roar_cancelled"

            # 4단계: S6 만 꿈틀 꿈틀 (3회 반복)
            for _ in range(3):
                if not self.write6_with_overlap(
                    pick_symmetric(left_wiggle_1), 200, 50, cancel_event
                ):
                    return "tiger_roar_cancelled"
                if not self.write6_with_overlap(
                    pick_symmetric(left_wiggle_2), 200, 50, cancel_event
                ):
                    return "tiger_roar_cancelled"

            # 5단계: 3초 대기
            if not self.sleep_interruptible(3.0, cancel_event):
                return "tiger_roar_cancelled"

            # 6단계: 허리 복귀 (SERVO_WAIST_YAW_INIT = 90도)
            if self._send_callback:
                try:
                    self._send_callback(
                        {
                            "type": "command",
                            "command": "set_joint",
                            "id": 3,
                            "angle": 90,  # SERVO_WAIST_YAW_INIT
                            "time_ms": 1000,
                            "robot_id": "robot_backbone",
                            "who": "robot",
                        }
                    )
                except Exception:
                    pass

            # 7단계: base neutral 복귀
            if not self.return_to_neutral_and_notify(1000, cancel_event):
                return "tiger_roar_cancelled"

            return "tiger_roar_completed"
        except Exception as e:
            return f"error:{e}"
