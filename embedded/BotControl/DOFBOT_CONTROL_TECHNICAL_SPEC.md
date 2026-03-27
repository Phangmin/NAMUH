# DOFBOT 로봇팔 제어 기술 명세서

## 📋 목차

- [1. 개요](#1-개요)
- [2. 통신 프로토콜](#2-통신-프로토콜)
- [3. 각도 제어 메커니즘](#3-각도-제어-메커니즘)
- [4. API 레퍼런스](#4-api-레퍼런스)

---

## 1. 개요

### 1.1 하드웨어 구성

- **로봇팔**: 6축 DOFBOT (6 DOF - Degree of Freedom)
- **서보 모터**: 버스 서보(Bus Servo) 6개
- **통신 방식**: UART 직렬 통신 (115200 baud)
- **제어 보드**: STM32 기반 드라이버 보드

### 1.2 서보 구성

| 서보 ID | 관절                     | 각도 범위 | 특이사항                       |
| ------- | ------------------------ | --------- | ------------------------------ |
| S1      | Base (회전)              | 0° - 180° | 정방향 제어                    |
| S2      | Shoulder (어깨)          | 0° - 180° | **역방향 제어** (180° - angle) |
| S3      | Elbow (팔꿈치)           | 0° - 180° | **역방향 제어** (180° - angle) |
| S4      | Wrist (손목)             | 0° - 180° | **역방향 제어** (180° - angle) |
| S5      | Wrist Rotate (손목 회전) | 0° - 270° | 확장 범위                      |
| S6      | Gripper (그리퍼)         | 0° - 180° | 정방향 제어                    |

---

## 2. 통신 프로토콜

### 2.1 UART 직렬 통신 구성

```python
serial.Serial(
    port="/dev/myserial",  # 또는 "/dev/serial/by-path/..."
    baudrate=115200,
    timeout=0.2
)
```

### 2.2 데이터 프레임 구조

#### 기본 명령 프레임

```
[HEAD] [DEVICE_ID] [LENGTH] [FUNCTION] [DATA...] [CHECKSUM]
```

| 필드      | 크기    | 값        | 설명                          |
| --------- | ------- | --------- | ----------------------------- |
| HEAD      | 1 byte  | 0xFF      | 프레임 시작 마커              |
| DEVICE_ID | 1 byte  | 0xFC      | 장치 식별자                   |
| LENGTH    | 1 byte  | 0x03-0x11 | 데이터 길이 (FUNCTION + DATA) |
| FUNCTION  | 1 byte  | 0x10-0x60 | 명령 타입                     |
| DATA      | N bytes | -         | 명령별 데이터                 |
| CHECKSUM  | 1 byte  | -         | 검증합 (모든 바이트 합 % 256) |

#### 단일 서보 제어 프레임 예시 (FUNCTION: 0x10 + id)

```
0xFF 0xFC 0x07 [0x10+id] [pos_H] [pos_L] [time_H] [time_L] [checksum]
```

#### 6축 동시 제어 프레임 (FUNCTION: 0x1D, 0x1E)

```
0xFF 0xFC 0x11 [0x1D|0x1E]
[s1_H] [s1_L] [s2_H] [s2_L] [s3_H] [s3_L]
[s4_H] [s4_L] [s5_H] [s5_L] [s6_H] [s6_L]
[time_H] [time_L] [checksum]
```

### 2.3 체크섬 계산

```python
checksum = sum(cmd, start_index) & 0xFF
# 예: sum([0xFF, 0xFC, 0x07, 0x11, ...], 5) & 0xFF
```

---

## 3. 각도 제어 메커니즘

### 3.1 각도-펄스 변환 (Angle to Pulse Conversion)

#### S1, S2, S3, S4, S6 (0° - 180°)

```python
# 펄스 범위: 900 ~ 3100 (2200 step)
pulse = int((3100 - 900) * (angle - 0) / (180 - 0) + 900)
```

**변환 공식 유도:**

```
pulse = 900 + (angle / 180) * 2200
      = 900 + angle * 12.222...
```

| 각도 | 펄스 값 |
| ---- | ------- |
| 0°   | 900     |
| 90°  | 2000    |
| 180° | 3100    |

#### S5 (0° - 270°) - 확장 범위

```python
# 펄스 범위: 380 ~ 3700 (3320 step)
pulse = int((3700 - 380) * (angle - 0) / (270 - 0) + 380)
```

**변환 공식 유도:**

```
pulse = 380 + (angle / 270) * 3320
      = 380 + angle * 12.296...
```

| 각도 | 펄스 값 |
| ---- | ------- |
| 0°   | 380     |
| 135° | 2040    |
| 270° | 3700    |

### 3.2 역방향 제어 메커니즘

S2, S3, S4 서보는 **하드웨어 장착 방향**으로 인해 논리적 각도와 물리적 각도가 반대입니다.

```python
# 소프트웨어 레벨 보정
if id in [2, 3, 4]:
    angle = 180 - angle
```

**예시:**

- 논리적 0° → 물리적 180° → 펄스 3100
- 논리적 90° → 물리적 90° → 펄스 2000
- 논리적 180° → 물리적 0° → 펄스 900

### 3.3 시간 제어 (Time Control)

```python
time_ms = 1000  # 1초 동작
time_H = (time_ms >> 8) & 0xFF  # 상위 바이트
time_L = time_ms & 0xFF          # 하위 바이트
```

**동작 방식:**

- 시간(ms) 지정 시 해당 시간 동안 부드럽게 이동
- 시간이 짧을수록 빠른 동작, 길수록 느린 동작
- 최소 권장: 100ms, 최대: 65535ms (약 65초)

### 3.4 펄스-각도 역변환 (Pulse to Angle Conversion)

서보 각도 읽기 시 사용:

#### S1, S2, S3, S4, S6

```python
# 수신된 펄스 값
pulse = (servo_H << 8) | servo_L

# 펄스 → 각도 변환
angle = int((180 - 0) * (pulse - 900) / (3100 - 900) + 0)

# S2, S3, S4는 역방향 보정
if id in [2, 3, 4]:
    angle = 180 - angle
```

#### S5

```python
angle = int((270 - 0) * (pulse - 380) / (3700 - 380) + 0)
```

---

## 4. API 레퍼런스

### 4.1 초기화 및 기본 제어

#### `__init__(com="/dev/myserial")`

**설명:** Arm_Device 객체 초기화 및 시리얼 포트 연결

```python
arm = Arm_Device(com="/dev/serial/by-path/...")
```

**파라미터:**

- `com` (str): 시리얼 포트 경로

---

### 4.2 서보 각도 제어

#### `Arm_serial_servo_write(id, angle, time)`

**설명:** 단일 서보 각도 제어

```python
arm.Arm_serial_servo_write(1, 90, 1000)  # S1을 90도로 1초에 걸쳐 이동
```

**파라미터:**

- `id` (int): 서보 ID (1-6, 0은 전체 제어)
- `angle` (int): 목표 각도 (0-180° 또는 S5는 0-270°)
- `time` (int): 동작 시간 (ms)

**내부 동작:**

1. 각도 → 펄스 값 변환
2. S2, S3, S4는 180° - angle 보정
3. UART 프레임 생성 및 전송

---

#### `Arm_serial_servo_write6(s1, s2, s3, s4, s5, s6, time)`

**설명:** 6개 서보 동시 제어 (개별 각도 지정)

```python
arm.Arm_serial_servo_write6(90, 90, 0, 60, 90, 90, 1500)
```

**파라미터:**

- `s1-s6` (int): 각 서보의 목표 각도
- `time` (int): 동작 시간 (ms)

**특징:**

- 모든 서보가 동일한 시간에 목표 각도 도달
- 좌표 동기화된 부드러운 동작 가능

---

#### `Arm_serial_servo_write6_array(joints, time)`

**설명:** 6개 서보 동시 제어 (배열 입력)

```python
joints = [90, 90, 0, 60, 90, 90]
arm.Arm_serial_servo_write6_array(joints, 1500)
```

**파라미터:**

- `joints` (list): 6개 서보 각도 배열 [s1, s2, s3, s4, s5, s6]
- `time` (int): 동작 시간 (ms)

**Function Code:** 0x1E

---

#### `Arm_serial_servo_write_any(id, angle, time)`

**설명:** 임의 ID 버스 서보 제어 (1-250 범위)

```python
arm.Arm_serial_servo_write_any(7, 90, 1000)  # ID 7번 서보 제어
```

**파라미터:**

- `id` (int): 서보 ID (1-250, 0은 전체 제어)
- `angle` (int): 목표 각도 (0-180°)
- `time` (int): 동작 시간 (ms)

---

### 4.3 서보 상태 읽기

#### `Arm_serial_servo_read(id)`

**설명:** 서보 현재 각도 읽기

```python
current_angle = arm.Arm_serial_servo_read(1)  # S1 현재 각도 읽기
print(f"S1 current angle: {current_angle}°")
```

**파라미터:**

- `id` (int): 서보 ID (1-6)

**반환값:**

- `int`: 현재 각도 (0-180° 또는 S5는 0-270°)
- `None`: 읽기 실패

**내부 동작:**

1. 서보 상태 요청 명령 전송 (0x30 + id)
2. 응답 수신 (펄스 값)
3. 펄스 → 각도 변환
4. S2, S3, S4는 180° - angle 보정

---

#### `Arm_serial_servo_read_any(id)`

**설명:** 임의 ID 서보 각도 읽기

```python
angle = arm.Arm_serial_servo_read_any(7)
```

**파라미터:**

- `id` (int): 서보 ID (1-250)

**반환값:**

- `int`: 현재 각도 (0-180°)
- `None`: 읽기 실패

---

### 4.4 서보 설정 및 캘리브레이션

#### `Arm_serial_servo_write_offset_switch(id)`

**설명:** 서보 중간 위치 오프셋 설정 (캘리브레이션)

```python
# 서보를 90도 위치로 이동 후 호출
arm.Arm_serial_servo_write_offset_switch(1)  # S1 오프셋 설정
arm.Arm_serial_servo_write_offset_switch(0)  # 전체 초기화
```

**파라미터:**

- `id` (int): 서보 ID (1-6 설정, 0은 초기화)

**사용 시나리오:**

1. 로봇팔 조립 후 각 관절을 물리적 90° 위치로 수동 조정
2. 전원 인가 후 해당 함수 호출
3. 서보 내부에 중간 위치 오프셋 저장

---

#### `Arm_serial_servo_write_offset_state()`

**설명:** 오프셋 설정 상태 확인

```python
state = arm.Arm_serial_servo_write_offset_state()
# 0: 해당 서보 ID 없음
# 1: 성공
# 2: 실패(범위 초과)
```

---

#### `Arm_serial_set_torque(onoff)`

**설명:** 서보 토크 ON/OFF

```python
arm.Arm_serial_set_torque(0)  # 토크 OFF (수동 조작 가능)
arm.Arm_serial_set_torque(1)  # 토크 ON (제어 활성화)
```

**파라미터:**

- `onoff` (int): 1=ON, 0=OFF

**활용:**

- 토크 OFF: 서보 수동 조작 가능 (학습 모드)
- 토크 ON: 정상 제어 모드

---

#### `Arm_serial_set_id(id)`

**설명:** 서보 ID 변경

```python
arm.Arm_serial_set_id(7)  # 현재 연결된 서보 ID를 7번으로 변경
```

**파라미터:**

- `id` (int): 새로운 서보 ID

**주의사항:**

- 한 번에 하나의 서보만 연결된 상태에서 실행

---

### 4.5 RGB LED 제어

#### `Arm_RGB_set(red, green, blue)`

**설명:** 로봇팔 RGB LED 색상 설정

```python
arm.Arm_RGB_set(255, 0, 0)    # 빨강
arm.Arm_RGB_set(0, 255, 0)    # 초록
arm.Arm_RGB_set(0, 0, 255)    # 파랑
arm.Arm_RGB_set(255, 255, 0)  # 노랑
```

**파라미터:**

- `red` (int): 빨강 밝기 (0-255)
- `green` (int): 초록 밝기 (0-255)
- `blue` (int): 파랑 밝기 (0-255)

---

#### `Arm_Product_Select(index)`

**설명:** 제품 색상 프리셋 선택 (1-6)

```python
arm.Arm_Product_Select(1)  # 프리셋 색상 1번 적용
```

**파라미터:**

- `index` (int): 색상 프리셋 인덱스 (1-6)

---

### 4.6 부저 제어

#### `Arm_Buzzer_On(delay=0xFF)`

**설명:** 부저 활성화

```python
arm.Arm_Buzzer_On(100)   # 100ms 후 자동 꺼짐
arm.Arm_Buzzer_On(0xFF)  # 계속 울림 (기본값)
```

**파라미터:**

- `delay` (int): 자동 꺼짐 시간 (0xFF는 계속 울림)

---

#### `Arm_Buzzer_Off()`

**설명:** 부저 비활성화

```python
arm.Arm_Buzzer_Off()
```

---

### 4.7 동작 학습 및 재생

#### `Arm_Button_Mode(mode)`

**설명:** K1 버튼 모드 설정

```python
arm.Arm_Button_Mode(0)  # 기본 모드
arm.Arm_Button_Mode(1)  # 학습 모드
```

**파라미터:**

- `mode` (int): 0=기본, 1=학습

---

#### `Arm_Action_Study()`

**설명:** 현재 자세를 동작 그룹에 기록

```python
arm.Arm_Action_Study()  # 현재 포즈 저장
```

**사용 시나리오:**

1. 토크 OFF로 수동 조작
2. 원하는 자세 설정
3. Arm_Action_Study() 호출
4. 반복하여 동작 시퀀스 생성

---

#### `Arm_Read_Action_Num()`

**설명:** 저장된 동작 그룹 개수 읽기

```python
num = arm.Arm_Read_Action_Num()
print(f"저장된 동작 수: {num}")
```

**반환값:**

- `int`: 저장된 동작 그룹 개수

---

#### `Arm_Action_Mode(mode)`

**설명:** 저장된 동작 실행 모드 설정

```python
arm.Arm_Action_Mode(0)  # 정지
arm.Arm_Action_Mode(1)  # 1회 실행
arm.Arm_Action_Mode(2)  # 반복 실행
```

**파라미터:**

- `mode` (int): 0=정지, 1=1회, 2=반복

---

#### `Arm_Clear_Action()`

**설명:** 저장된 모든 동작 초기화

```python
arm.Arm_Clear_Action()
```

---

### 4.8 PWM 서보 제어 (레거시)

#### `Arm_PWM_servo_write(id, angle)`

**설명:** PWM 서보 제어 (0-180°)

```python
arm.Arm_PWM_servo_write(1, 90)
```

**파라미터:**

- `id` (int): 서보 ID (1-6, 0은 전체)
- `angle` (int): 각도 (0-180°)

**Note:** 버스 서보가 아닌 일반 PWM 서보 제어용

---

### 4.9 시스템 제어

#### `Arm_reset()`

**설명:** 드라이버 보드 재시작

```python
arm.Arm_reset()
```

---

#### `Arm_ping_servo(id)`

**설명:** 서보 상태 확인 (Ping)

```python
status = arm.Arm_ping_servo(1)
# 0xDA: 정상
# 0x00: 데이터 없음
# 기타: 서보 오류
```

**파라미터:**

- `id` (int): 서보 ID (1-250)

**반환값:**

- `int`: 서보 상태 코드

---

## 5. 고급 활용 패턴

### 5.1 부드러운 동작 시퀀스 (Overlap Scheduling)

```python
def smooth_sequence():
    # 기본 동작 (끊김 있음)
    arm.Arm_serial_servo_write6_array([90, 90, 0, 60, 90, 90], 1000)
    time.sleep(1.0)
    arm.Arm_serial_servo_write6_array([45, 45, 45, 45, 90, 90], 1000)
    time.sleep(1.0)

    # 개선된 동작 (오버랩 적용 - 80% 지점에서 다음 동작 시작)
    arm.Arm_serial_servo_write6_array([90, 90, 0, 60, 90, 90], 1000)
    time.sleep(0.8)  # 80% 지점
    arm.Arm_serial_servo_write6_array([45, 45, 45, 45, 90, 90], 1000)
    time.sleep(0.8)
```

### 5.2 안전한 I/O 직렬화 (멀티스레딩)

```python
import threading

arm_lock = threading.Lock()

def safe_servo_write(id, angle, time_ms):
    with arm_lock:
        arm.Arm_serial_servo_write(id, angle, time_ms)
        time.sleep(0.01)  # 명령 간 최소 간격
```

### 5.3 현재 각도 읽기 (재시도 로직)

```python
def read_servo_angle_safe(id, max_retries=3):
    for attempt in range(max_retries):
        angle = arm.Arm_serial_servo_read(id)
        if angle is not None:
            return angle
        time.sleep(0.005)
    return None  # 읽기 실패
```

### 5.4 각도 범위 검증

```python
def validate_angles(joints):
    """6개 관절 각도 유효성 검증"""
    if len(joints) != 6:
        return False

    # S1-S4, S6: 0-180
    for i in [0, 1, 2, 3, 5]:
        if not (0 <= joints[i] <= 180):
            return False

    # S5: 0-270
    if not (0 <= joints[4] <= 270):
        return False

    return True
```

---

## 6. 통신 프로토콜 상세 명세

### 6.1 Function Code 매핑

| Code    | 기능               | 설명                     |
| ------- | ------------------ | ------------------------ |
| 0x01    | VERSION            | 펌웨어 버전 읽기         |
| 0x02    | RGB_SET            | RGB LED 색상 설정        |
| 0x03    | BUTTON_MODE        | K1 버튼 모드 설정        |
| 0x04    | PRODUCT_SELECT     | 제품 색상 프리셋         |
| 0x05    | RESET              | 보드 재시작              |
| 0x06    | BUZZER             | 부저 제어                |
| 0x0A    | UART_SERVO         | 서보 상태 응답           |
| 0x0B    | UART_SUBS          | 구독 데이터              |
| 0x10+id | SERVO_WRITE        | 단일 서보 제어 (id: 1-6) |
| 0x18    | SET_ID             | 서보 ID 설정             |
| 0x19    | SERVO_WRITE_ANY    | 임의 ID 서보 제어        |
| 0x1A    | TORQUE             | 토크 스위치              |
| 0x1B    | OFFSET_STATE       | 오프셋 상태 읽기         |
| 0x1C    | OFFSET_SWITCH      | 오프셋 설정              |
| 0x1D    | SERVO_WRITE6       | 6축 동시 제어 (버전 1)   |
| 0x1E    | SERVO_WRITE6_ARRAY | 6축 동시 제어 (버전 2)   |
| 0x20    | ACTION_MODE        | 동작 실행 모드           |
| 0x22    | ACTION_NUM         | 동작 개수 읽기           |
| 0x23    | CLEAR_ACTION       | 동작 초기화              |
| 0x24    | ACTION_STUDY       | 동작 학습                |
| 0x2A    | UART_RESULT        | 결과 응답                |
| 0x30+id | SERVO_READ         | 서보 각도 읽기 (id: 1-6) |
| 0x33    | UART_STATE         | 상태 응답                |
| 0x37    | SERVO_READ_ANY     | 임의 ID 서보 읽기        |
| 0x38    | PING_SERVO         | 서보 상태 확인           |
| 0x50+id | PWM_SERVO          | PWM 서보 제어 (id: 1-6)  |
| 0x57    | PWM_SERVO_ALL      | PWM 전체 제어            |
| 0x60+id | SPEECH             | 음성 관련 (id별)         |

### 6.2 에러 코드

| 코드 | 의미                    |
| ---- | ----------------------- |
| 0x00 | 데이터 없음 / 통신 실패 |
| 0xDA | 정상 (서보 Ping 응답)   |
| 기타 | 서보 하드웨어 오류      |

---

## 7. 성능 및 제약사항

### 7.1 타이밍 제약

- **명령 간 최소 간격**: 10ms (0.01초)
- **응답 대기 시간**: 1-2ms
- **서보 읽기 재시도**: 최대 3-5회

### 7.2 각도 정밀도

- **펄스 분해능**:
  - S1-S4, S6: 약 0.08°/step (2200 steps / 180°)
  - S5: 약 0.08°/step (3320 steps / 270°)
- **실제 정밀도**: ±1° (기계적 백래시 포함)

### 7.3 통신 신뢰성

- **체크섬 검증**: 모든 명령/응답에 적용
- **재전송 메커니즘**: 응용 레벨에서 구현 필요
- **버퍼 오버플로**: 연속 명령 시 10ms 간격 권장

---

## 8. 트러블슈팅

### 8.1 서보가 응답하지 않음

```python
# 1. 서보 상태 확인
status = arm.Arm_ping_servo(1)
if status != 0xDA:
    print("서보 오류 또는 연결 끊김")

# 2. 토크 상태 확인
arm.Arm_serial_set_torque(1)  # 토크 ON 확인

# 3. 보드 재시작
arm.Arm_reset()
time.sleep(1.0)
```

### 8.2 각도 읽기 실패 (None 반환)

```python
# 원인: 타이밍 이슈 또는 노이즈
# 해결: 재시도 + 딜레이
for _ in range(3):
    angle = arm.Arm_serial_servo_read(1)
    if angle is not None:
        break
    time.sleep(0.005)
```

### 8.3 부정확한 각도

```python
# 원인: 오프셋 미설정
# 해결: 캘리브레이션 수행
arm.Arm_serial_set_torque(0)  # 토크 OFF
input("모든 서보를 90도 위치로 수동 조정 후 Enter...")
for i in range(1, 7):
    arm.Arm_serial_servo_write_offset_switch(i)
    time.sleep(0.5)
```

---

## 9. 예제 코드

### 9.1 기본 초기화 및 홈 포지션 이동

```python
import Arm_Lib
import time

# 초기화
arm = Arm_Lib.Arm_Device(com="/dev/myserial")
time.sleep(0.2)

# 홈 포지션 (모든 서보 90도)
home_position = [90, 90, 90, 90, 90, 90]
arm.Arm_serial_servo_write6_array(home_position, 2000)
time.sleep(2.0)

print("홈 포지션 도달")
```

### 9.2 간단한 Pick & Place 동작

```python
# 1. 준비 자세
ready = [90, 150, 20, 20, 90, 30]
arm.Arm_serial_servo_write6_array(ready, 1500)
time.sleep(1.5)

# 2. 물체 위치로 이동
approach = [45, 120, 50, 80, 90, 30]
arm.Arm_serial_servo_write6_array(approach, 1000)
time.sleep(1.0)

# 3. 그리퍼 닫기
arm.Arm_serial_servo_write(6, 90, 500)  # S6 (Gripper) 90도
time.sleep(0.5)

# 4. 들어올리기
lift = [45, 150, 30, 30, 90, 90]
arm.Arm_serial_servo_write6_array(lift, 1000)
time.sleep(1.0)

# 5. 목표 위치로 회전
target = [135, 150, 30, 30, 90, 90]
arm.Arm_serial_servo_write6_array(target, 1500)
time.sleep(1.5)

# 6. 그리퍼 열기
arm.Arm_serial_servo_write(6, 30, 500)
time.sleep(0.5)

# 7. 홈으로 복귀
arm.Arm_serial_servo_write6_array(ready, 2000)
```

### 9.3 현재 각도 읽기 및 출력

```python
import Arm_Lib
import time

arm = Arm_Lib.Arm_Device()
time.sleep(0.2)

print("현재 서보 각도:")
for i in range(1, 7):
    angle = arm.Arm_serial_servo_read(i)
    if angle is not None:
        print(f"S{i}: {angle}°")
    else:
        print(f"S{i}: 읽기 실패")
    time.sleep(0.01)
```

---

## 10. 참고 자료

### 10.1 관련 문서

- DOFBOT 사용자 매뉴얼
- 버스 서보 프로토콜 명세서
- STM32 드라이버 보드 회로도

### 10.2 추가 학습 자료

- UART 시리얼 통신 기초
- 로봇 기구학(Forward/Inverse Kinematics)
- PID 제어 이론
- 멀티스레딩 동시성 제어

---

## 부록 A: 빠른 참조 카드

### 필수 명령어

```python
# 초기화
arm = Arm_Lib.Arm_Device(com="/dev/myserial")

# 단일 서보 제어
arm.Arm_serial_servo_write(id, angle, time_ms)

# 6축 동시 제어
arm.Arm_serial_servo_write6_array([s1,s2,s3,s4,s5,s6], time_ms)

# 각도 읽기
angle = arm.Arm_serial_servo_read(id)

# 토크 제어
arm.Arm_serial_set_torque(1)  # ON
arm.Arm_serial_set_torque(0)  # OFF

# LED 제어
arm.Arm_RGB_set(r, g, b)

# 부저
arm.Arm_Buzzer_On()
arm.Arm_Buzzer_Off()
```

### 각도 범위

- S1, S2, S3, S4, S6: **0° - 180°**
- S5 (손목 회전): **0° - 270°**

### 역방향 보정 대상

- **S2, S3, S4**: 내부적으로 180° - angle 적용됨

---

**작성일**: 2025-11-28  
**버전**: 1.0  
**작성자**: NAMUH Project - Embedded Team
