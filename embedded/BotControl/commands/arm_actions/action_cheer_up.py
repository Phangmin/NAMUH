import time
from typing import Optional, Dict, Any, List
from .action_base import ActionBase


class ActionCheerUp(ActionBase):
    """아자아자 응원 제스처

    - 앞으로 찌르기 동작 (2회 반복)
    - 팔 들기 동작 (3회 반복)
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
            # 백본에 cheer_up 명령 전송 (머리 움직임)
            if self._send_callback:
                try:
                    self._send_callback(
                        {
                            "type": "command",
                            "command": "cheer_up",
                            "robot_id": "robot_backbone",
                            "who": "robot",
                        }
                    )
                except Exception:
                    pass

            # 왼손 각도 정의
            # 1. 팔 들기 - 앞으로 찌르기 준비 (800ms)
            left_pose1 = [0, 67, 0, 90, 0, 90]

            # 2. 앞으로 찌르기 (300ms)
            left_pose2 = [53, 22, 67, 86, 0, 180]

            # 3. 팔 들기 (600ms)
            left_pose3 = [0, 70, 30, 80, 0, 90]

            # 4. 팔 살짝 내리기 (400ms)
            left_pose4 = [0, 140, 0, 40, 0, 90]

            # 왼손인지 오른손인지 확인
            is_left = self.robot_id_lower == "robot_left"

            # 1-2 반복 2번 (앞으로 찌르기) - 왼손만 움직임
            for i in range(2):
                # 1번 자세: 팔 들기 - 앞으로 찌르기 준비
                if is_left:
                    if not self.write6_with_overlap(left_pose1, 700, 50, cancel_event):
                        return "cheer_up_cancelled"
                else:
                    # 오른손은 대기
                    if not self.sleep_interruptible(0.7, cancel_event):
                        return "cheer_up_cancelled"

                # 2번 자세: 앞으로 찌르기
                if is_left:
                    if not self.write6_with_overlap(left_pose2, 280, 50, cancel_event):
                        return "cheer_up_cancelled"
                else:
                    # 오른손은 대기
                    if not self.sleep_interruptible(0.28, cancel_event):
                        return "cheer_up_cancelled"

                # 2번 동작 후 500ms 대기
                if not self.sleep_interruptible(0.4, cancel_event):
                    return "cheer_up_cancelled"

            # 3-4 반복 3번 (팔 들기) - 양손 모두 미러링하여 움직임
            for i in range(3):
                # 3번 자세: 팔 들기
                if not self.write6_with_overlap(
                    self.mirror_s1_s5(left_pose3) if not is_left else left_pose3,
                    500,
                    50,
                    cancel_event,
                ):
                    return "cheer_up_cancelled"

                # 4번 자세: 팔 살짝 내리기
                if not self.write6_with_overlap(
                    self.mirror_s1_s5(left_pose4) if not is_left else left_pose4,
                    350,
                    50,
                    cancel_event,
                ):
                    return "cheer_up_cancelled"

            # base neutral 복귀
            if not self.return_to_neutral_and_notify(1000, cancel_event):
                return "cheer_up_cancelled"

            return "cheer_up_completed"
        except Exception as e:
            return f"error:{e}"
