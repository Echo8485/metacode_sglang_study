# RunPod 실습 환경 · 결과 다운로드 · 예산 가이드

이 문서는 **Windows 수강생이 RTX 4090 한 장으로 6회차 실습과 과제를 완료하는 기본 경로**입니다. 로컬 Git/Python 설치와 mock 서버 점검은 [Windows 수강생 가이드](windows_student_guide.md)를 먼저 마치세요.

> **기본 경로는 방법 A입니다.** 공식 **Runpod PyTorch** 템플릿 → Web Terminal에서 설치 → JupyterLab으로 결과 다운로드 → **Terminate** 순서로 진행합니다. 방법 B는 강사가 공식 SGLang 이미지를 지정한 반만 사용합니다.
>
> **$20는 수업·과제·최종 프로젝트를 합친 계획 예산입니다. 완료를 보장하는 검증된 비용이 아닙니다.** 특히 H100 리허설 결과를 RTX 4090의 시간·비용으로 간주하면 안 됩니다. Deploy 화면의 실제 단가, 준비 시간, 재실행, 저장 공간 비용을 확인하세요.

## 0. 매번 지킬 세 가지

- [ ] GPU를 켜기 전에 오늘 실행할 `lab.md`/`assignment.md` 명령과 종료 시각을 적었습니다.
- [ ] 실험이 끝나면 서버 프로세스뿐 아니라 **RunPod Pod 자체**를 종료합니다.
- [ ] Terminate 전에 결과 `.tgz`, 필요한 trace를 내려받고, Billing에서 실제 비용을 확인합니다.

`bash common/stop.sh`는 SGLang 서버만 끕니다. **GPU 임대를 끝내는 버튼은 RunPod 콘솔의 Stop 또는 Terminate입니다.**

---

## 1. 계정 만들고 $20 크레딧 준비하기

1. [RunPod 가입 페이지](https://www.console.runpod.io/signup)에서 계정을 만들고 이메일을 인증합니다. 공식 빠른 시작은 2단계 인증 설정도 권장합니다.[34]
2. 왼쪽 메뉴 **Billing**으로 이동합니다.
3. 충전 금액에서 **$20**를 선택합니다. 목록에 없으면 **Other → 20**을 입력하고 결제를 완료합니다. RunPod는 선불 크레딧에서 compute와 storage 요금을 차감하며, 현재 잔액과 거래 내역을 같은 Billing 페이지에서 보여 줍니다.[18]
4. **Auto-pay는 켜지 않습니다.** 예산 초과 자동 결제를 피하기 위한 수업 기본 설정입니다.
5. **Settings → Notification settings → General notifications → Edit → Low balance notification**을 켜고 threshold를 **$3**으로 둡니다. 잔액 알림은 자동 종료 기능이 아니므로 Pod를 켠 채 두어도 됩니다.[18]
6. 다음을 확인합니다.
   - [ ] Billing의 사용 가능 잔액이 최소 $20입니다.
   - [ ] 결제 영수증이나 카드 명세가 아니라 RunPod **크레딧 잔액**을 확인했습니다.
   - [ ] 과제 제출용 GitHub 계정과 RunPod 결제 계정을 혼동하지 않습니다.

> 잔액이 $0이 되면 실행 중인 Pod가 강제로 멈추고, network volume이 없는 Pod는 종료되어 데이터를 복구할 수 없다는 것이 RunPod의 안내입니다. 이 과정의 Volume Disk는 network volume과 다릅니다. 결과는 항상 Pod 밖에 보관하세요.[18]

---

## 2. GPU와 템플릿: 반 전체 공통 설정

### 2.1 GPU 조건

| 항목 | 수업 기본값 | 확인할 이유 |
|---|---|---|
| Cloud | **Community Cloud** | 가격과 재고는 호스트마다 다릅니다. |
| GPU | **NVIDIA GeForce RTX 4090, 24 GB, 1장** | 멀티 GPU 실습은 하지 않습니다. |
| Host CUDA | **13.0 이상 모두 선택** | 낮은 driver 호스트를 배치에서 제외합니다. |
| NVIDIA driver | **580 이상** | CUDA 13.x의 최소 driver 범위입니다.[48] |
| Container Disk | **40 GB** | 이미지, SGLang 의존성, 설치 캐시를 담습니다. |
| Volume Disk | **20 GB, `/workspace`** | 저장소, 모델 캐시, 결과를 Stop 사이에 보관합니다. |
| Network Volume | **사용하지 않음** | 별도 영구 과금과 데이터 관리 부담을 피합니다. |

같은 RTX 4090이라도 지역·호스트·재고에 따라 시간당 가격이 달라집니다. **예전 가격표나 다른 학생의 단가가 아니라, 지금 Deploy Summary에 표시된 단가**를 기록하세요. 4090이 없으면 임의로 H100을 배포하지 말고 강사에게 문의하세요. 다른 GPU의 측정값을 4090 결과와 직접 비교하면 안 됩니다.

### 2.2 방법 A(기본)와 방법 B(강사 지정만)

| 항목 | **A. Runpod PyTorch — 기본** | **B. SGLang 공식 이미지 — 선택** |
|---|---|---|
| Container Image | `runpod/pytorch:2.2.0-cu1300-torch2150-ubuntu2404` | `lmsysorg/sglang:v0.5.23-runtime` |
| 이미지 확인 근거 | RunPod 공식 PyTorch 이미지 목록의 CUDA 13.0 기본 이미지[51] | SGLang v0.5.23 Docker Hub 태그[54] |
| Container Disk | **40 GB** | **50 GB** |
| Volume Disk | **20 GB**, `/workspace` | **20 GB**, `/workspace` |
| Container Start Command | **비워 둠 — 이미지 기본값 사용** | `sleep infinity` |
| JupyterLab | 공식 템플릿의 **Start Jupyter notebook** 켜기 | 기본 경로로 보장하지 않음 |
| SGLang 설치 | `common/setup_pod.sh`가 v0.5.23과 필요한 의존성 설치 | 이미 v0.5.23이면 설치를 건너뜀 |
| 누가 쓰는가 | **모든 수강생의 기본값** | 강사가 사전 리허설 후 지정한 반 |

방법 A의 공식 기본 이미지는 Python 3.12를 기본으로 제공합니다. RunPod base 이미지에는 SSH/Jupyter 구성이 포함되며, 공식 템플릿 배포 옵션에서 Jupyter 시작을 선택할 수 있습니다.[52] `setup_pod.sh`를 마친 뒤에는 **최종 환경이 템플릿의 원래 PyTorch가 아니라 수업이 고정한 SGLang v0.5.23 의존성인지** `logs/env.txt`로 확인합니다.

방법 B의 SGLang Dockerfile은 CUDA 13.0.3, Python 3.12를 사용하고 기본 명령은 `/bin/bash`입니다. 따라서 대화형 작업을 위해 Start Command를 `sleep infinity`로 지정합니다.[53] runtime 이미지가 크므로 첫 pull에는 시간이 걸릴 수 있고, 그 시간도 과금에 포함된다고 보수적으로 계획하세요.

---

## 3. 방법 A: Pod를 정확히 배포하기

아래는 현재 RunPod의 **기본 배포 화면** 기준입니다. 공식 문서도 **+ New → Pod → Workload/Compute/Storage/Summary** 순서를 사용합니다.[34]

### 3.1 Workload

1. RunPod 콘솔 오른쪽 위 **+ New → Pod**를 클릭합니다.
2. **Workload → Template** 검색 상자에 `Runpod PyTorch`를 입력하고 **공식 RunPod 템플릿**을 선택합니다.
3. 선택된 이미지가 `runpod/pytorch:2.2.0-cu1300-torch2150-ubuntu2404`인지 확인합니다. 화면의 기본 태그가 바뀌어 다른 값이 보이면 배포하지 말고 강사에게 확인하세요. 임의의 community template를 고르지 않습니다.
4. Pod name을 `sglang-s01-<github-id>`처럼 바꿉니다. 회차와 과제 실행을 구분하기 쉽습니다.
5. **Options → Start Jupyter notebook**을 켭니다. **SSH terminal access**는 이 기본 경로에서 필요 없으므로 끕니다. Web Terminal은 SSH 키 없이 사용할 수 있습니다.[31]
6. **Container Start Command는 비워 둡니다.** `/start.sh` 같은 명령을 임의로 덮어쓰지 않습니다.

### 3.2 Region과 Compute

1. **Region**은 `Any region`으로 둡니다.
2. **Compute → Available**를 엽니다.
3. **Filter**를 열고 다음을 설정합니다.
   - **Cloud type → Community**
   - **CUDA Versions → 13.0과 그보다 새 버전**
4. 화면에 `Additional filters`라는 이름이 보이는 배포 UI라면 같은 위치에서 **Additional filters → CUDA Versions**를 엽니다. RunPod는 CUDA 호환성 문제 시 이 필터로 호스트를 제한하도록 안내합니다.[14]
5. `RTX 4090`을 검색하고 **24 GB / 1 GPU / On-Demand** 카드를 선택합니다.
6. `Out of capacity`이면 **Deploy when available을 켜지 않습니다.** 예상하지 못한 시간에 자동 배포되어 과금되는 것을 막기 위해 강사에게 알립니다.

### 3.3 Storage와 가격

1. **Storage → Container disk**를 **40 GB**로 설정합니다.
2. Persistent storage에서 **Volume disk**를 선택하고 **20 GB**, mount path는 **`/workspace`**로 설정합니다.
3. Network volume은 선택하지 않습니다.
4. 오른쪽 **Summary**에서 다음을 메모합니다.
   - [ ] GPU 이름과 개수: `RTX 4090`, `1`
   - [ ] GPU 시간당 가격: `$______ / hour`
   - [ ] 실행 중 storage 가격과 stopped storage 가격
   - [ ] Template 이미지와 두 disk 크기
5. **Deploy Pod**를 클릭합니다. 결제 수단이 없다는 안내가 나오면 §1로 돌아가 크레딧을 충전합니다.

### 3.4 Web Terminal과 환경 검증

1. Pod가 `Running`이 되면 Pod를 펼치고 **Connect**를 클릭합니다.
2. **Web Terminal → Start → Open Web Terminal**을 클릭합니다. Start가 응답하지 않으면 페이지를 새로고침합니다.[31]
3. 다음을 실행합니다.

   ```bash
   nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
   python3 --version
   pwd
   ```

4. 예상 결과:
   - GPU 이름에 `RTX 4090`이 보입니다.
   - driver의 첫 숫자가 **580 이상**입니다.
   - Python이 **3.11 이상**입니다.
   - `/workspace`가 아니면 다음 명령에서 먼저 `cd /workspace`를 실행하면 됩니다.

> driver가 580 미만이면 Pod 안에서 driver를 업그레이드하지 마세요. 결과를 남길 필요가 없는 새 Pod이므로 **Terminate → CUDA 13.0+ 필터 확인 → 새 Pod 배포**가 안전합니다. `common/setup_pod.sh`도 이 조건을 검사하고 낮은 driver에서 종료합니다.

---

## 4. Pod 안에 저장소와 SGLang 준비하기

### 4.1 저장소 받기

**Pod에는 GitHub 인증 정보를 저장하지 않습니다.** 원본 저장소를 HTTPS로 읽기 전용 clone하고, 결과는 다운로드한 뒤 로컬 fork에서 제출합니다.

```bash
cd /workspace
git clone --branch main https://github.com/mlleo/metacode_sglang_study.git
cd metacode_sglang_study
```

이미 폴더가 있다면 `git clone`을 반복하지 않습니다. Stop 후 같은 Volume Disk를 이어 쓰는 경우에는 다음을 실행합니다.

```bash
cd /workspace/metacode_sglang_study
git status --short
git pull --ff-only origin main
```

로컬 변경이 있어 `pull`이 멈추면 변경을 덮어쓰거나 삭제하지 말고 강사에게 보여 주세요.

### 4.2 설치와 모델 다운로드

```bash
bash common/setup_pod.sh
```

이 스크립트는 다음을 순서대로 합니다.

- [ ] GPU와 driver를 확인합니다.
- [ ] SGLang이 없거나 버전이 다르면 **0.5.23**을 설치합니다.
- [ ] `matplotlib`, `pandas`, `requests`를 설치합니다.
- [ ] `Qwen/Qwen3-1.7B` 모델 파일을 `/workspace/hf_cache` 아래에 내려받습니다.
- [ ] GPU, driver, SGLang, PyTorch, CUDA, 모델 정보를 **`logs/env.txt`**에 기록합니다.

마지막에 `셋업 완료. 다음: bash common/launch.sh baseline`이 보이면 성공입니다. 실제 버전도 확인합니다.

```bash
cat logs/env.txt
```

### 4.3 첫 서버 연기 테스트

```bash
bash common/launch.sh baseline
python3 common/client.py --prompt "The capital of France is" --allow-eos
bash common/stop.sh
```

- `launch.sh`는 `logs/server_baseline.log`를 만들고 `/health`가 준비될 때까지 기다립니다.
- 첫 실행에는 weight 로딩과 CUDA graph capture 등이 포함되므로 바로 완료되지 않을 수 있습니다. 다른 Web Terminal에서 `tail -f logs/server_baseline.log`로 확인하고, `Ctrl-C`는 tail만 종료합니다.
- 서버를 다시 띄우기 전에는 항상 `bash common/stop.sh`를 실행합니다. **GPU 한 장에 서버 두 개를 띄우지 않습니다.**

> Stop 후 같은 Pod을 재시작하면 `/workspace`의 저장소와 모델 캐시는 남지만 **Container Disk의 설치 환경은 지워집니다.** 따라서 Resume 뒤에는 `bash common/setup_pod.sh`를 다시 실행하세요. RunPod도 Stop 시 `/workspace` Volume Disk는 보존하지만 Container Disk는 지워진다고 안내합니다.[14][49]

---

## 5. 방법 B: 강사가 지정한 경우만

방법 A를 이미 배포했다면 B를 추가로 만들지 마세요. Pod 두 개가 동시에 과금됩니다.

1. **Templates → New Template**를 클릭합니다. RunPod의 템플릿 생성 경로도 이 순서입니다.[39]
2. 다음 값만 입력합니다.

   | 필드 | 값 |
   |---|---|
   | Name | `sglang-course-v0.5.23-runtime` |
   | Container Image | `lmsysorg/sglang:v0.5.23-runtime` |
   | Container Disk | `50 GB` |
   | Volume Disk | `20 GB` |
   | Volume Mount Path | `/workspace` |
   | Container Start Command | `sleep infinity` |

3. **Save Template** 후 이 템플릿으로 §3과 같은 **RTX 4090 / Community / CUDA 13.0+ / 1 GPU** 조건으로 배포합니다.
4. **Connect → Web Terminal → Start → Open Web Terminal**에서 §4를 실행합니다.
5. 이 경로에서는 JupyterLab이 보이지 않을 수 있습니다. 강사가 안내한 다운로드 방식을 사용하고, 임의로 포트를 공개하거나 인증 없는 Jupyter를 띄우지 마세요.

---

## 6. 한 GPU 실험의 표준 작업 순서

모든 회차에서 같은 순서를 반복합니다. 회차별 필수 명령은 [Windows 수강생 가이드의 6회차 작업표](windows_student_guide.md)에 있습니다.

1. **시작 기록:** Deploy Summary의 시간당 단가와 시작 시각을 `gpu_usage_log.csv`에 적습니다.
2. **준비:** 저장소 clone/pull → `bash common/setup_pod.sh` → `logs/env.txt` 확인.
3. **짧게 검증:** 긴 sweep 전에 필수 스크립트의 작은 실행이나 첫 조건이 끝까지 도는지 확인합니다.
4. **서버 하나만 실행:** 스크립트가 서버를 관리하는 경우에는 수동 `launch.sh`를 중복 실행하지 않습니다.
5. **로그와 결과 확인:** 요청 수가 모두 성공했는지, CSV/JSONL이 생겼는지 확인합니다. 오류가 난 실행도 원인을 기록합니다.
6. **서버 종료:** `bash common/stop.sh`.
7. **압축과 다운로드:** §7. Terminate하기 전에 Windows에서 파일이 열리는지 확인합니다.
8. **Pod Terminate:** §8. Pods 목록에서 사라졌는지 확인합니다.
9. **비용 기록:** Billing → Billing Explorer에서 실제 비용과 종료 시각을 기록합니다.

> 같은 결과 파일에 여러 번 실행하면 CSV/JSONL에 행이 **추가**되는 스크립트가 있습니다. 같은 tag의 서버 로그는 다시 덮어쓸 수도 있습니다. 재실행 전에 이전 결과를 다운로드하거나 새 출력 경로/tag를 사용하고, 보고서에 실제 사용한 실행을 명시하세요.

---

## 7. 결과 압축과 JupyterLab 다운로드

### 7.1 압축하기

각 회차의 `lab.md`에 있는 이름을 우선 사용합니다. 일반 형식은 다음과 같습니다. `SESSION`에는 `s01`부터 `s06`까지 해당 값을 넣습니다.

```bash
cd /workspace/metacode_sglang_study
bash common/stop.sh
mkdir -p figures
SESSION=s01
tar czf "${SESSION}_$(date +%m%d).tgz" results logs figures
ls -lh "${SESSION}_"*.tgz
```

예: `s01_1201.tgz`. 이 명령은 결과 원시 데이터와 서버 로그를 함께 보관합니다. **`profiles/`는 기본 압축에 넣지 않습니다.** 큰 trace 전체를 PR에 올리지 않기 위해서입니다.

### 7.2 JupyterLab에서 내려받기

1. RunPod **Pods → 해당 Pod → Connect**를 엽니다.
2. **HTTP Services → Jupyter Lab**을 클릭합니다. 공식 Runpod PyTorch 템플릿에서는 이 경로로 접속합니다.[31]
3. JupyterLab 왼쪽 파일 브라우저에서 `/workspace/metacode_sglang_study`로 이동합니다.
4. 방금 만든 `.tgz` 파일을 **마우스 오른쪽 버튼 → Download**로 내려받습니다.
5. Windows **다운로드** 폴더에서 파일 크기가 Pod의 `ls -lh` 결과와 비슷한지 확인합니다.
6. Git Bash에서 압축 목록을 확인합니다.

   ```bash
   tar -tzf ~/Downloads/s01_1201.tgz
   ```

   `results/...`, `logs/env.txt`가 보여야 합니다. 날짜는 실제 파일명으로 바꿉니다.

### 7.3 Session 6 trace 보관

**기본 경로인 제공 H100 set 세 개를 비교하는 경우** trace는 이미 저장소의 `docs/worked-results/data/`에 있습니다. Pod에서 받을 필요 없이 로컬 clone의 같은 파일을 Perfetto에 열고, 보고서에 H100 set임을 명시합니다. 학생 4090 c1과 제공 H100의 다른 두 trace를 섞지 않습니다.

**강사가 자신의 4090 set을 요구한 경우에는** `profile_decode.sh`가 `profiles/<tag>/run.*/` 아래에 `*-DECODE.trace.json.gz`를 만듭니다. 세 set은 모두 같은 Pod에서 만들고, Perfetto 스크린샷을 만들 trace 하나를 JupyterLab에서 내려받습니다.

1. 왼쪽 파일 브라우저에서 `profiles/c1_nograph/run.*/`로 이동합니다.
2. `-DECODE.trace.json.gz` 파일을 오른쪽 버튼 → Download합니다.
3. 로컬에서 [Perfetto UI](https://ui.perfetto.dev)를 열고 파일을 끌어다 놓습니다.
4. 스크린샷만 `figures/`에 넣고, 큰 trace는 PR에 포함하지 않습니다. 재현 명령과 trace의 GPU·SGLang 버전을 README에 적습니다.

---

## 8. Stop과 Terminate — 헷갈리지 않기

|  | **Stop (■)** | **Terminate (휴지통)** |
|---|---|---|
| GPU 점유/과금 | GPU를 반납합니다. | GPU를 반납합니다. |
| Container Disk | 지워집니다. | 지워집니다. |
| 이번 과정의 Volume Disk `/workspace` | 남고 stopped storage 요금이 발생합니다. | **Pod과 함께 삭제됩니다.** |
| Network Volume | 사용하지 않으므로 해당 없음 | 사용하지 않으므로 해당 없음 |
| 다시 설치 | Resume 후 `setup_pod.sh` 재실행 | 새 Pod에서 clone와 setup 재실행 |
| 언제 | 같은 날 짧게 쉬고 곧 이어갈 때만 | **결과 다운로드 후 기본 종료 방법** |

RunPod는 Volume Disk가 Stop 사이에 유지되지만 stopped 상태에서도 요금이 발생하고, Terminate하면 network volume 외 데이터가 영구 삭제된다고 안내합니다.[14][18][49]

### Terminate 체크리스트

- [ ] `bash common/stop.sh`를 실행했습니다.
- [ ] `.tgz`와 필요한 trace를 Windows에 내려받았습니다.
- [ ] `tar -tzf`로 압축 내용을 확인했습니다.
- [ ] Pods → 해당 Pod → **Terminate(휴지통) → Terminate Pod**를 확인했습니다.
- [ ] Pods 목록에서 Pod가 완전히 사라졌습니다.
- [ ] Billing에서 더 이상 실행 중인 Pod가 아닌지 확인했습니다.

**Stop은 종료의 대체품이 아닙니다.** 다음 날까지 잊을 가능성이 있으면 Terminate하세요.

---

## 9. 예산 ($20) 배분

계획 단가는 **시간당 $0.60**입니다. 실제 청구 단가가 아니라 설치·이미지 pull·재시작 여유를 포함해 세운 계획값입니다.

| 회차 | 수업 실습 | 과제 | 소계 | 계획상 GPU 시간 |
|---|---:|---:|---:|---:|
| 1. 기초 & 첫 서버 | $0.9 (셋업 포함) | $0.9 | $1.8 | 약 3.0 h |
| 2. 아키텍처 & batching | $0.8 | $1.2 | $2.0 | 약 3.3 h |
| 3. KV cache & Radix | $0.8 | $1.2 | $2.0 | 약 3.3 h |
| 4. 스케줄러 | $0.8 | $1.2 | $2.0 | 약 3.3 h |
| 5. 실행 & 최적화 | $1.0 | $1.5 | $2.5 | 약 4.2 h |
| 6. 벤치마크 & 비용 | $0.8 | — | $0.8 | 약 1.3 h |
| 최종 프로젝트 | — | $4.0 | $4.0 | 약 6.7 h |
| **예비비** | | | **$4.9** | 재실행·실수·storage 대비 |
| **합계** | | | **$20.0** | |

### 예산을 시간으로 바꾸는 법

`사용 가능 분 = 60 × 이번에 쓸 금액 ÷ Deploy Summary의 시간당 가격`입니다. 설치, 서버 시작, 결과 다운로드에 쓸 시간을 먼저 뺍니다. 저장 공간 요금은 별도로 확인합니다.

- 수업 CSV를 재사용할 수 있는 과제는 같은 측정을 다시 하지 않습니다.
- 긴 sweep 전에는 짧은 실행으로 오류를 먼저 찾습니다.
- 그래프와 보고서는 **Pod를 Terminate한 뒤 로컬에서** 만듭니다.
- 예산이 부족하면 무단으로 측정을 생략하지 말고 강사에게 기준 데이터를 요청합니다.
- 이 표는 H100에서 시간이나 비용이 검증되었다는 뜻이 아닙니다. 본인의 RTX 4090 기록으로 다음 실행 계획을 조정하세요.

### GPU 사용 기록

[GPU 사용 기록 템플릿](../templates/gpu_usage_log.csv)을 복사해 각 제출 폴더의 `gpu_usage_log.csv`로 관리합니다.

| 열 | 기록 방법 |
|---|---|
| `date`, `start`, `end` | 실제 날짜와 시각. README에 KST 등 시간대를 적습니다. |
| `gpu`, `cloud` | 예: `RTX 4090`, `community` |
| `usd_per_hour` | Deploy Summary의 실제 GPU 단가 |
| `cost_usd` | 가능하면 Billing Explorer의 실제 청구액. 추정이면 README에 추정이라고 표시 |
| `session`, `what` | `s01`, `lab`, `assignment`, `final` 등으로 구분하고 실행 내용 기록 |

템플릿의 예시 행을 자신의 사용량인 것처럼 제출하지 마세요. 실패한 실행과 설치에 쓴 시간도 기록합니다.

---

## 10. RunPod 문제 해결

| 증상 | 순서대로 확인 |
|---|---|
| `OCI runtime create failed`, `CUDA driver version is insufficient` | Pod에서 고칠 수 있는 문제가 아닙니다. Terminate → **CUDA Versions 13.0+** 필터 → 새 Pod. |
| `setup_pod.sh`가 driver 580 미만이라고 종료 | 위와 같이 재배포합니다. 컨테이너 안에 driver를 설치하지 않습니다. |
| Python 3.11 미만 오류 | 방법 A의 지정 이미지와 `python3 --version`을 확인합니다. 다른 임의 템플릿을 쓰지 말고 강사에게 문의합니다. |
| `No space left on device` | `df -h`, `du -sh /workspace/hf_cache` 확인. Container Disk 40 GB(B는 50 GB)인지 확인하고, 불필요한 trace를 결과에서 제외합니다. 디스크를 늘릴 수 없으면 재배포합니다. |
| `Address already in use`, `launch.sh`의 기존 서버 경고 | `bash common/stop.sh` → `curl http://127.0.0.1:30000/health`가 연결되지 않는지 확인 → 다시 launch. |
| 서버 준비 시간 초과 | `tail -n 80 logs/server_<tag>.log` 확인. 같은 명령을 여러 터미널에서 중복 실행하지 않습니다. OOM/driver/포트/다운로드 오류 중 무엇인지 먼저 구분합니다. |
| `CUDA out of memory` | `bash common/stop.sh` → `nvidia-smi`에서 다른 python 프로세스 확인. 실습에 없는 임의 플래그를 추가하지 말고 로그를 보고서에 남깁니다. |
| 요청 수만큼 끝나지 않음 | 해당 `logs/bench_*.log`, `logs/server_*.log`를 보관합니다. 같은 파일에 재실행해 섞지 말고 새 출력 경로로 다시 실행합니다. |
| Web Terminal 연결이 끊김 | 다시 Connect → Open Web Terminal → `cd /workspace/metacode_sglang_study`. `launch.sh`의 nohup 서버는 남았을 수 있으므로 `tail -f logs/server_<tag>.log`와 `nvidia-smi`로 확인합니다. foreground sweep은 끊겼을 수 있으므로 결과 수를 확인하고 미완료면 새 경로로 재실행합니다. |
| Jupyter Lab이 `Not Ready` | 공식 템플릿의 Start Jupyter notebook이 켜져 있는지 확인하고 잠시 후 새로고침. Web Terminal은 계속 사용할 수 있습니다. |
| 결과를 다운로드하기 전 Terminate함 | Volume Disk도 삭제되므로 복구할 수 없습니다. 다음 실행부터는 다운로드와 `tar -tzf` 확인을 종료 조건으로 삼습니다. |

긴 작업에는 **선택 사항**으로 `tmux new -s lab`을 사용할 수 있습니다. 다시 접속한 뒤 `tmux attach -t lab`으로 복귀합니다. 그래도 작업 종료와 Pod 종료는 별개입니다.

## Sources

[14] https://docs.runpod.io/pods/manage-pods — Manage Pods
[18] https://docs.runpod.io/accounts-billing/billing
[31] https://docs.runpod.io/pods/connect-to-a-pod — Connection options
[34] https://docs.runpod.io/get-started — Deploy your first Pod
[39] https://docs.runpod.io/pods/templates/manage-templates — Manage Pod templates
[48] https://docs.nvidia.com/cuda/cuda-toolkit-release-notes — CUDA Toolkit Release Notes
[49] https://raw.githubusercontent.com/runpod/docs/main/pods/storage/types.mdx
[51] https://raw.githubusercontent.com/runpod/containers/main/official-templates/pytorch/README.md
[52] https://raw.githubusercontent.com/runpod/containers/main/official-templates/base/README.md
[53] https://raw.githubusercontent.com/sgl-project/sglang/v0.5.23/docker/Dockerfile
[54] https://hub.docker.com/v2/repositories/lmsysorg/sglang/tags/v0.5.23-runtime
