# Windows 수강생 가이드 — 설치부터 6회차 실습·과제까지

이 문서는 **Git과 Python이 설치되어 있지 않은 Windows 초보자**를 위한 기본 경로입니다. WSL은 필요하지 않습니다. 명령어는 **Git Bash**에 입력하고, GPU 실습은 RunPod의 Linux Web Terminal에서 합니다.

> **전체 경로**
>
> `Git for Windows → Git Bash → Python 3.12 → GitHub fork/clone → .venv → mock 서버 → RunPod RTX 4090 1장 → 결과 다운로드 → 로컬 그래프/보고서 → fork에 push → 원본 저장소에 PR`
>
> RunPod 배포·과금·다운로드의 화면 단계는 [RunPod 가이드](runpod_guide.md), 제출 명령은 [학생 제출 가이드](student_submission_guide.md)가 담당합니다. 이 문서는 설치와 **회차별로 무엇을 실행하고 남기는지** 설명합니다.

## 명령어를 읽는 규칙

- `<github-id>`처럼 꺾쇠괄호가 있는 부분은 **괄호까지 지우고 본인 값으로 바꿉니다.** 예: `<github-id>` → `honggildong`.
- 코드 블록의 명령만 복사합니다. 아래 예시 출력의 `Python 3.12.x` 같은 부분은 입력하지 않습니다.
- **로컬 Git Bash**와 **RunPod Web Terminal**을 구분하세요. 로컬에서는 활성화 후 `python`, Pod에서는 `python3`를 씁니다.
- 명령을 한 줄씩 실행하고 오류를 확인합니다. 오류가 났는데 다음 블록으로 넘어가지 않습니다.
- Git Bash에서 붙여넣기는 **마우스 오른쪽 버튼 → Paste** 또는 **Shift+Insert**입니다. `Ctrl-C`는 실행 중인 프로그램을 중단하는 키입니다.

---

## 1. 개강 전 최종 체크리스트

- [ ] GitHub 계정과 RunPod 계정을 만들고 로그인했습니다.
- [ ] RunPod Billing에 **$20 계획 예산**을 충전했습니다.
- [ ] Git Bash에서 `git --version`이 동작합니다.
- [ ] `py -V:3.12 --version`이 `Python 3.12.x`를 출력합니다.
- [ ] 원본 저장소를 fork하고 로컬에 clone했습니다.
- [ ] `.venv`를 활성화하면 프롬프트 앞에 `(.venv)`가 보입니다.
- [ ] mock 서버와 `common/client.py`가 GPU 없이 끝까지 실행됐습니다.
- [ ] [RunPod 가이드](runpod_guide.md)의 **방법 A** 배포 조건을 확인했습니다.
- [ ] 과제 제출 폴더와 마감 규칙을 이해했습니다.

$20는 완주가 보장된 실측 비용이 아니라 계획 기준입니다. RTX 4090의 실제 단가와 본인 사용 시간을 기록해야 합니다.

---

## 2. Git for Windows 설치

공식 Git 다운로드 페이지는 Windows용 최신 x64 설치 파일을 제공합니다.[19]

### 2.1 설치 파일 받기

1. 브라우저에서 <https://git-scm.com/install/windows>를 엽니다.
2. **Git for Windows/x64 Setup**을 클릭합니다. ARM64 PC가 아니라면 **x64**를 선택합니다.
3. 내려받은 `Git-...-64-bit.exe`를 더블클릭합니다.
4. Windows 보안 확인이 나오면 게시자와 파일 이름을 확인하고 **예**를 누릅니다.

### 2.2 설치 화면 선택

각 화면에서 아래 값을 확인하고 **Next**를 누릅니다. 표에 없는 고급 옵션은 바꾸지 않습니다.

| 설치 화면 | 수업 기본 선택 |
|---|---|
| Select Destination Location | 기본 경로 유지 |
| Select Components | 기본 구성 유지. **Git Bash Here**, Git LFS가 포함된 상태 |
| Select Start Menu Folder | `Git` 유지 |
| Choosing the default editor used by Git | 초보자는 드롭다운에서 **Notepad** 선택 |
| Adjusting the name of the initial branch | **Let Git decide** 유지 |
| Adjusting your PATH environment | **Git from the command line and also from 3rd-party software** |
| Choosing the SSH executable | **Use bundled OpenSSH** |
| Choosing HTTPS transport backend | **Use the OpenSSL library** |
| Configuring the line ending conversions | **Checkout Windows-style, commit Unix-style line endings** |
| Configuring the terminal emulator | **Use MinTTY** |
| Choose the default behavior of `git pull` | 기본값 유지 |
| Choose a credential helper | **Git Credential Manager** |
| Configuring extra options | 기본값 유지. symbolic links 옵션은 임의로 켜지 않음 |

**Install → Finish**를 클릭합니다. 줄바꿈 기본값은 Windows 작업 파일은 CRLF로 보고, 커밋에는 LF를 저장하도록 돕습니다. Git 공식 안내의 Windows `core.autocrlf=true`와 같은 방향입니다.[2]

### 2.3 Git Bash 열고 확인하기

1. Windows 시작 메뉴에서 `Git Bash`를 검색해 엽니다.
2. 다음을 실행합니다.

   ```bash
   git --version
   ```

3. 예상 출력 형식:

   ```text
   git version 2.x.y.windows.1
   ```

버전 숫자는 최신 설치 파일에 따라 달라도 됩니다. `command not found`이면 모든 터미널을 닫고 Git Bash를 다시 열어도 같은지 확인하고 §14를 봅니다.

### 2.4 Git Bash 기본 조작

```bash
pwd
cd ~
mkdir -p ~/study
cd ~/study
pwd
```

- `~`는 현재 Windows 사용자의 홈 디렉터리입니다.
- Git Bash에서 Windows `C:\Users\이름`은 보통 `/c/Users/이름`입니다.
- 한글 이름·공백이 있는 바탕화면 경로에서 문제가 생기지 않도록 이 과정에서는 **`~/study`**를 사용합니다.

### 2.5 커밋 작성자 설정

Git은 커밋에 이름과 이메일을 기록하므로 최초 한 번 설정해야 합니다.[1]

```bash
git config --global user.name "<표시할-이름>"
git config --global user.email "<GitHub-계정-이메일>"
git config --global core.autocrlf true
git config --global --list
```

- `<표시할-이름>`은 실명이나 수업에서 쓸 이름입니다.
- 이메일은 GitHub 계정에서 사용 중인 주소를 씁니다. 비밀번호나 토큰이 아닙니다.
- 출력에서 `user.name`, `user.email`, `core.autocrlf=true`, `credential.helper`를 확인합니다.

---

## 3. Python 3.11 이상 설치

이 과정은 로컬 mock 서버와 그래프 작성에 **Python 3.12**를 고정합니다. Pod의 SGLang 환경은 `setup_pod.sh`가 따로 구성하므로, 노트북에 SGLang이나 PyTorch를 설치하지 않습니다.

현재 Python 공식 Windows 안내는 **Python install manager**를 사용하고, 프로젝트별 virtual environment를 권장합니다.[7]

### 3.1 Python install manager 설치

1. <https://www.python.org/downloads/>를 엽니다.
2. **Python install manager**의 Windows 설치 파일을 찾아 내려받습니다.
3. 파일을 더블클릭하고 **Install**을 클릭합니다.
4. runtime 설치 중 `%LocalAppData%\Python\bin`을 PATH에 추가할지 묻는 창이 나오면 **추가**를 선택합니다.
5. 설치가 끝나면 **열린 Git Bash 창을 모두 닫고 새 Git Bash**를 엽니다.

### 3.2 Python 3.12 설치와 확인

```bash
py install 3.12
py list
py -V:3.12 --version
```

예상 출력:

```text
Python 3.12.x
```

`py install <TAG>`와 `py -V:<TAG>`는 Python install manager의 공식 명령입니다.[7] 이미 다른 Python이 있어도 삭제하지 말고 위 명령으로 3.12를 명시하면 됩니다.

---

## 4. GitHub fork와 로컬 clone

### 4.1 GitHub에서 fork 만들기

1. <https://github.com/mlleo/metacode_sglang_study>에 로그인한 상태로 접속합니다.
2. 오른쪽 위 **Fork → Create a new fork**를 클릭합니다.
3. **Owner**에 본인 계정을 선택합니다.
4. Repository name은 `metacode_sglang_study`로 유지합니다.
5. **Copy the `main` branch only**가 선택된 상태로 둡니다.
6. **Create fork**를 클릭합니다. GitHub 공식 fork 절차와 같은 경로입니다.[21]
7. 주소가 `https://github.com/<github-id>/metacode_sglang_study`인지 확인합니다.

**fork는 제출용 복사본, 원본은 수업 자료 배포본**입니다. PR은 나중에 본인 fork의 브랜치에서 원본 `main`으로 보냅니다.

### 4.2 Git Bash에서 clone

`<github-id>`를 실제 GitHub ID로 바꿔 실행합니다.

```bash
cd ~/study
git clone --branch main https://github.com/<github-id>/metacode_sglang_study.git
cd metacode_sglang_study
git remote add upstream https://github.com/mlleo/metacode_sglang_study.git
git remote -v
```

예상 remote 구성:

```text
origin    https://github.com/<github-id>/metacode_sglang_study.git (fetch)
origin    https://github.com/<github-id>/metacode_sglang_study.git (push)
upstream  https://github.com/mlleo/metacode_sglang_study.git (fetch)
upstream  https://github.com/mlleo/metacode_sglang_study.git (push)
```

- `origin`: 내 fork. 과제 브랜치를 push하는 곳입니다.
- `upstream`: 원본. 수업 자료를 fetch하는 곳입니다. 학생은 원본에 직접 push하지 않습니다.

공식 clone 안내는 저장소의 **Code** 메뉴에서 HTTPS URL을 복사하는 방법도 설명하지만, 이 문서는 위 명령 하나로 통일합니다.[22]

---

## 5. 가상환경 `.venv`와 패키지 설치

Windows에서 venv 활성화 스크립트는 `bin`이 아니라 **`Scripts`** 아래에 있습니다.[20]

### 5.1 최초 한 번

```bash
cd ~/study/metacode_sglang_study
py -V:3.12 -m venv .venv
source .venv/Scripts/activate
python --version
python -c "import sys; print(sys.executable); assert sys.version_info >= (3, 11)"
python -m pip install --upgrade pip
python -m pip install requests matplotlib pandas
```

확인 사항:

- [ ] 프롬프트가 `(.venv)`로 시작합니다.
- [ ] `python --version`이 **3.11 이상**, 이 경로에서는 **3.12.x**입니다.
- [ ] `sys.executable` 경로에 저장소 아래 `.venv`가 포함됩니다.

패키지 import를 검사합니다.

```bash
python -c "import requests, matplotlib, pandas; print('local dependencies: OK')"
```

예상 출력:

```text
local dependencies: OK
```

### 5.2 새 Git Bash를 열 때마다

설치를 반복하지 말고 저장소로 이동해 활성화만 합니다.

```bash
cd ~/study/metacode_sglang_study
source .venv/Scripts/activate
python --version
```

`(.venv)`가 없으면 `python`이 다른 설치본을 가리킬 수 있으므로 패키지 설치나 그래프 작성을 시작하지 않습니다.

---

## 6. GPU 없이 mock 서버 테스트

> mock 숫자는 **가짜입니다.** GPU 성능 예측이나 과제 측정값으로 제출하면 안 됩니다. 목적은 Python, HTTP 클라이언트, 출력 경로가 동작하는지 확인하는 것입니다.

저장소 루트와 활성화된 venv에서 실행합니다.

```bash
cd ~/study/metacode_sglang_study
source .venv/Scripts/activate
python common/mock_server.py > mock_server.log 2>&1 &
MOCK_PID=$!
python -c 'from common.client import wait_ready; wait_ready(timeout=10)'
python common/client.py --input-len 128
kill "$MOCK_PID"
```

성공 기준:

- [ ] `wait_ready`가 오류 없이 반환됩니다.
- [ ] 클라이언트가 TTFT/ITL/E2E 등의 측정 결과를 출력하고 명령 프롬프트로 돌아옵니다.
- [ ] `kill` 뒤 mock 서버가 종료됩니다.

중간에 오류가 나면 mock 프로세스를 남기지 않도록 다음을 실행합니다.

```bash
kill "$MOCK_PID"
```

`MOCK_PID` 변수는 같은 Git Bash 창에만 있습니다. 창을 닫았다면 §14.3의 “mock 서버와 포트”를 참고하세요.

선택으로 최종 프로젝트 runner도 GPU 없이 점검할 수 있습니다. 이때는 본인 트랙으로 `mixed`를 바꾸고, 결과 폴더 이름에 반드시 `mock-`을 유지합니다.

```bash
python common/mock_server.py > mock_server.log 2>&1 &
MOCK_PID=$!
python -c 'from common.client import wait_ready; wait_ready(timeout=10)'
python final_projects/run.py mixed --profiles pilot \
  --mock-url http://127.0.0.1:30000 --out results/final/mock-mixed
python final_projects/analyze.py results/final/mock-mixed
kill "$MOCK_PID"
```

---

## 7. 매 회차 반복하는 한 GPU 작업 흐름

### 수업 전 — 로컬에서

- [ ] Git Bash → 저장소 이동 → `source .venv/Scripts/activate`.
- [ ] 지난 과제 PR을 마감 전에 제출했는지 확인합니다.
- [ ] 해당 회차 `README.md`에서 **필수 실습 번호**를 확인합니다.
- [ ] `lab.md`와 `assignment.md`를 읽고 실행할 명령을 미리 열어 둡니다.
- [ ] 코드 수정이나 mock 점검은 GPU 없이 마칩니다.
- [ ] RunPod Billing 잔액과 이번 회차 예산을 확인합니다.

### 수업 중 — RunPod에서

1. [RunPod 가이드 §3–4](runpod_guide.md)대로 Pod 하나를 배포하고 `setup_pod.sh`를 마칩니다.
2. 아래 회차별 **필수 명령**을 실행합니다. 선택 실습은 강사가 시간을 안내할 때만 합니다.
3. `bash common/stop.sh`로 서버를 끄고 결과를 압축합니다.
4. JupyterLab으로 `.tgz`를 내려받고 `tar -tzf`로 확인한 뒤 **Terminate**합니다.
5. GPU 사용 시각과 실제 비용을 기록합니다.

### 수업 후 — 로컬에서

1. 다운로드한 압축을 **수업/과제가 구분된 폴더**에 풉니다.
2. `.venv`에서 그래프와 손계산·코드 리딩·보고서를 작성합니다. GPU는 켜지 않습니다.
3. 추가 GPU 측정이 필요한 과제만 새 Pod에서 실행하고 같은 종료 절차를 반복합니다.
4. [학생 제출 가이드](student_submission_guide.md)대로 브랜치를 만들고 원시 결과와 `gpu_usage_log.csv`를 포함해 PR합니다.
5. **Session 1–5 과제는 다음 회차 시작 24시간 전**까지 PR합니다. Session 6 실습 결과는 강사 공지, 최종 프로젝트는 **Session 8 발표 시작 24시간 전**까지 PR합니다.

> 아래 회차별 **로컬 분석 명령**은 다운로드한 CSV/JSON을 저장소 루트의 `results/`에 모아 둔 상태를 가정합니다. `results/`와 `figures/`는 `.gitignore` 대상이므로 작업에는 안전하지만, 제출할 파일은 [학생 제출 가이드](student_submission_guide.md)대로 `submissions/sessionNN/<github-id>/`에도 복사해야 합니다. 같은 파일명의 수업·과제 결과는 덮어쓰지 말고 과제의 최종본을 사용하거나 폴더를 구분하세요.

---

## 8. Session 1 — 추론 기초와 첫 SGLang 서버

자료: [회차 안내](../session01_fundamentals/README.md) · [전체 실습](../session01_fundamentals/lab.md) · [과제 명세](../session01_fundamentals/assignment.md)

### 8.1 수업 전

- [ ] §1–6의 로컬 설치와 mock 테스트를 마칩니다.
- [ ] RunPod $20 크레딧과 GitHub fork를 확인합니다.
- [ ] `lecture.md`의 예측 질문을 찾아 숫자를 적을 노트를 준비합니다.

### 8.2 필수 실습 0·1·3·5

Pod에서 저장소 루트 `/workspace/metacode_sglang_study`인지 확인한 뒤 실행합니다. **HF `generate()`와 SGLang의 공정한 비교는 수업이 아니라 과제 Part C에서 둘 다 실행합니다.**

```bash
bash common/setup_pod.sh
python3 session01_fundamentals/code/manual_decode.py \
  --out-len 64 --out results/s01_manual.csv
bash common/launch.sh baseline
grep -E "Load weight end|KV Cache is allocated|max_total_num_tokens=|CUDA graph end" \
  logs/server_baseline.log
python3 common/kvcalc.py Qwen/Qwen3-1.7B --params-b 1.72
python3 session01_fundamentals/code/first_requests.py
bash common/stop.sh
tar czf s01_$(date +%m%d).tgz results logs
```

- [ ] `results/s01_manual.csv`가 생겼습니다.
- [ ] `logs/server_baseline.log`와 `logs/env.txt`를 보관했습니다.
- [ ] 관찰 표의 숫자는 예시 출력을 베끼지 않고 **본인 로그/CSV**에서 옮겼습니다.
- [ ] `s01_MMDD.tgz` 다운로드 → Terminate → 비용 기록을 마쳤습니다.

수동 decode의 `decode_tok_per_s`와 SGLang 요청 전체 처리량은 측정 범위가 다릅니다. 이 둘만 비교해 엔진 우위를 주장하지 않습니다.

### 8.3 과제 — 다음 회차 24시간 전까지

- **GPU 없이:** Part A KV cache 계산, Part B roofline 계산, Part D 해석을 작성합니다. 공식과 대입 과정을 지우지 마세요.
- **C1, GPU 필수:** HF `generate()`와 SGLang을 같은 batch·입력 512·출력 64·반복 3회로 실행합니다. HF 전에는 서버를 꺼 GPU를 혼자 쓰게 합니다.

  ```bash
  bash common/stop.sh
  python3 session01_fundamentals/code/hf_generate_baseline.py \
    --batches 1,8,32 --in-len 512 --out-len 64 --repeat 3 \
    --out results/s01_hf.csv
  bash common/launch.sh s01_compare
  python3 session01_fundamentals/code/sglang_same_workload.py \
    --batches 1,8,32 --in-len 512 --out-len 64 --repeat 3 \
    --out results/s01_sglang.csv
  ```

- **C2, 같은 서버에서 이어서:** 입력 길이별 TTFT를 측정하고 로그 요약 후 종료합니다.

  ```bash
  for n in 128 512 2048; do
    python3 common/loadgen.py --num 3 --concurrency 1 --flush \
      --input-len "$n" --output-len 8 \
      --tag "s01_${n}" --out results/s01_ttft_vs_inlen.csv
  done
  python3 common/logparse.py logs/server_s01_compare.log \
    > results/s01_compare_log_summary.txt
  bash common/stop.sh
  tar czf s01_assignment_$(date +%m%d).tgz results logs
  ```

- **C3, 로컬에서:** 압축을 푼 CSV를 저장소 루트의 `results/`에 배치한 뒤 스키마 병합 도구와 그래프 명령을 실행합니다. 수업의 `s01_manual.csv`와 과제 CSV가 모두 필요합니다.

  ```bash
  python session01_fundamentals/code/prepare_plots.py \
    --manual results/s01_manual.csv \
    --hf-generate results/s01_hf.csv \
    --sglang results/s01_sglang.csv \
    --ttft results/s01_ttft_vs_inlen.csv \
    --out-dir results/s01_plots
  python common/plot.py results/s01_plots/s01_plot_batch.csv \
    --x batch --y tokens_per_s,batch_makespan_s --group scope --logx \
    --out figures/s01_engines.png
  python common/plot.py results/s01_plots/s01_plot_input.csv \
    --x input_len --y ms --group scope --logx \
    --out figures/s01_input_ttft.png
  ```

- **해석:** 실제로 빠른 엔진과 측정 범위를 먼저 적고, 가설 3개와 남은 교란을 씁니다. `batch_makespan_s`를 개별 요청 E2E라고 부르지 않습니다. 두 번째 그래프에는 HF prefill forward와 HTTP 포함 SGLang TTFT의 차이를 적습니다.
- **제출 파일:** `README.md`, `s01_manual.csv`, **`s01_hf.csv`**, `s01_sglang.csv`, `s01_ttft_vs_inlen.csv`, `server_s01_compare.log`, `env.txt`, `results/s01_plots/`의 원본 그래프 입력 CSV 2개와 PNG 2개, `gpu_usage_log.csv`. derived CSV만 남기고 원본 CSV를 빼지 않습니다.

---

## 9. Session 2 — 아키텍처와 Continuous Batching

자료: [회차 안내](../session02_architecture_batching/README.md) · [전체 실습](../session02_architecture_batching/lab.md) · [과제 명세](../session02_architecture_batching/assignment.md)

### 9.1 수업 전

- [ ] Session 1 PR을 Session 2 시작 24시간 전까지 제출했습니다.
- [ ] TokenizerManager / Scheduler / DetokenizerManager 세 이름을 `lecture.md`에서 찾아 봅니다.
- [ ] Session 1 결과 CSV가 로컬에 있고 RunPod에만 남아 있지 않은지 확인합니다.

### 9.2 필수 실습 2·3·4·6

```bash
bash common/setup_pod.sh
bash common/launch.sh baseline
python3 common/client.py --flush
python3 common/client.py --input-len 2000 --max-new-tokens 200
python3 session02_architecture_batching/code/staggered.py \
  --out results/s02_staggered.json --plot figures/s02_timeline.png
bash common/stop.sh
bash common/launch.sh s02_base
bash session02_architecture_batching/code/sweep_concurrency.sh \
  base "1 8 32 64 128" 512 256
python3 session02_architecture_batching/code/bench_to_csv.py \
  results/s02_base.jsonl --tag base
python3 common/logparse.py logs/server_s02_base.log \
  > results/s02_base_log_summary.txt
bash common/stop.sh
tar czf s02_$(date +%m%d).tgz results logs figures
```

- [ ] 한 요청의 Prefill/Decode 로그를 찾고 `#new-seq`, `#new-token`, `#running-req`를 기록했습니다.
- [ ] staggered 결과에서 요청이 도착 순서대로 끝나지 않는 이유를 타임라인으로 확인했습니다.
- [ ] 실습 2·3의 `server_baseline.log`와 **base sweep 전용 `server_s02_base.log`**를 분리했습니다.
- [ ] `results/s02_base.jsonl`과 변환된 `s02_base.csv`가 모두 있고, 각 동시성의 요청이 모두 성공했습니다.

실습 1 py-spy는 선택입니다. 실습 5 open-loop는 과제에서 소규모로 필수 확인합니다.

### 9.3 과제 — 다음 회차 24시간 전까지

SLO는 **p95 TTFT ≤ 500 ms, p95 ITL ≤ 50 ms**입니다. 답은 진짜 최대 capacity가 아니라 **highest measured compliant closed-loop grid point**입니다.

#### A1·A2 초기 sweep

**기본 Terminate 작업 흐름에서는 A1도 새 과제 Pod에서 다시 실행합니다.** 다음 단계의 확장을 초기 sweep와 같은 서버·전용 로그에서 이어서 해야 하기 때문입니다. 수업 CSV는 백업으로 보관하고, 수업 Pod가 아직 그대로 실행 중이고 전용 로그도 있을 때만 그 A1 결과를 재사용합니다. 순서는 **A1 초기 sweep → A1 확장·반복 → A2 초기 sweep → A2 확장·반복**입니다.

```bash
# A1: 새 과제 Pod에서 다시 시작
bash common/stop.sh
bash common/launch.sh s02_base
bash session02_architecture_batching/code/sweep_concurrency.sh \
  base "1 8 32 64 128" 512 256
python3 session02_architecture_batching/code/bench_to_csv.py \
  results/s02_base.jsonl --tag base
python3 session02_architecture_batching/code/find_capacity.py \
  results/s02_base.csv --slo p95_ttft_ms=500 --slo p95_itl_ms=50
```

#### 확장 — 필수

A1에서 최고 측정점이 통과하면 **같은 서버·전용 로그에서 256, 512, …로 늘려 첫 실패점**을 찾습니다. 예를 들어 base의 128이 통과하면:

```bash
bash session02_architecture_batching/code/sweep_concurrency.sh \
  base "256" 512 256
python3 session02_architecture_batching/code/bench_to_csv.py \
  results/s02_base.jsonl --tag base
python3 session02_architecture_batching/code/find_capacity.py \
  results/s02_base.csv --slo p95_ttft_ms=500 --slo p95_itl_ms=50
```

256도 통과하면 다음 점으로 올라갑니다.

#### A1 마지막 통과점과 첫 실패점 반복 — 필수

A1의 `LAST`와 `FIRST`를 실제 결과로 정하고 두 점을 **각각 2회 더** 측정합니다. 아래 32·64는 형식을 보이기 위한 예이므로 본인 값으로 바꿉니다.

```bash
LAST=32
FIRST=64
for rep in 2 3; do
  bash common/stop.sh
  bash common/launch.sh "base_r${rep}"
  bash session02_architecture_batching/code/sweep_concurrency.sh \
    "base_r${rep}" "$LAST $FIRST" 512 256
  python3 session02_architecture_batching/code/bench_to_csv.py \
    "results/s02_base_r${rep}.jsonl" --tag "base_r${rep}"
done
```

#### A2 초기 sweep·확장·반복 — 필수

이제 A2 전용 서버로 바꿔 같은 순서를 적용합니다. 먼저 초기 grid와 첫 실패점을 찾고, 그 `LAST`·`FIRST`를 두 번 더 측정합니다.

```bash
bash common/stop.sh
bash common/launch.sh in2k
bash session02_architecture_batching/code/sweep_concurrency.sh \
  in2k "1 8 32 64 128" 2048 256
python3 session02_architecture_batching/code/bench_to_csv.py \
  results/s02_in2k.jsonl --tag in2k
python3 session02_architecture_batching/code/find_capacity.py \
  results/s02_in2k.csv --slo p95_ttft_ms=500 --slo p95_itl_ms=50
```

최고 측정점이 통과하면 **같은 in2k 서버에서** `sweep_concurrency.sh in2k "256" 2048 256`처럼 올리고 CSV를 다시 만듭니다. 첫 실패점까지 찾은 뒤 반복합니다. 아래 `LAST=32`, `FIRST=64`도 예시이므로 본인 A2 결과로 바꿉니다.

```bash
LAST=32
FIRST=64
for rep in 2 3; do
  bash common/stop.sh
  bash common/launch.sh "in2k_r${rep}"
  bash session02_architecture_batching/code/sweep_concurrency.sh \
    "in2k_r${rep}" "$LAST $FIRST" 2048 256
  python3 session02_architecture_batching/code/bench_to_csv.py \
    "results/s02_in2k_r${rep}.jsonl" --tag "in2k_r${rep}"
done
```

A1·A2 모두 세 실행의 통과/실패를 각각 보고하고, 평균으로 판정이 갈리는 점을 숨기지 않습니다.

#### Open-loop 소규모 확인 — 필수

A1의 마지막 통과 grid point의 `request_throughput`으로 50%·100% 도착률을 계산하고 각 64개 요청을 보냅니다.

```bash
RATES=$(python3 - <<'PY'
import csv
rows = list(csv.DictReader(open("results/s02_base.csv")))
ok = [r for r in rows if float(r["p95_ttft_ms"]) <= 500 and float(r["p95_itl_ms"]) <= 50]
best = max(ok, key=lambda r: float(r["max_concurrency"]))
rate = float(best["request_throughput"])
print(f"{0.5 * rate:.6g} {rate:.6g}")
PY
)
bash common/stop.sh
bash common/launch.sh s02_open
bash session02_architecture_batching/code/sweep_rate.sh \
  open "$RATES" 512 256 64
python3 session02_architecture_batching/code/bench_to_csv.py \
  results/s02_open.jsonl --tag open
bash common/stop.sh
python3 common/logparse.py logs/server_s02_base.log > results/s02_base_log_summary.txt
python3 common/logparse.py logs/server_in2k.log > results/s02_in2k_log_summary.txt
python3 common/logparse.py logs/server_s02_open.log > results/s02_open_log_summary.txt
tar czf s02_assignment_$(date +%m%d).tgz results logs
```

이 두 점은 **최대 open-loop capacity**가 아니라 짧은 교차 확인입니다.

- **로컬에서:** throughput 그래프 2장, 마지막 통과점/첫 실패점과 3회 판정 표, open-loop 표, 팀장 답변 3–5문장을 작성합니다. 2K 효과는 짝이 맞는 원시 로그로 설명하고, `token usage`를 전체 radix cache 점유율로 오해하지 않습니다.
- **GPU 없이 Part C:** 세 프로세스 경계, 함수 세 개, TTFT/ITL 구간, prefill 선택 규칙을 포함한 아키텍처 다이어그램을 만듭니다. 시작 위치는 [코드 지도](code_map.md)입니다.
- **제출 파일:** 초기·확장·반복의 모든 `s02_*.jsonl|csv`, `s02_staggered.json`, `s02_open.jsonl|csv`, 전용 서버 로그와 요약, `env.txt`, 그래프 2장과 다이어그램, README, GPU 기록.

---

## 10. Session 3 — KV Cache와 RadixAttention

자료: [회차 안내](../session03_kvcache_radix/README.md) · [전체 실습](../session03_kvcache_radix/lab.md) · [과제 명세](../session03_kvcache_radix/assignment.md)

### 10.1 수업 전 — GPU 없이 실습 0

```bash
cd ~/study/metacode_sglang_study
source .venv/Scripts/activate
python session03_kvcache_radix/code/radix_sim.py ABCDE ABCXY ABCDEZ ABQR --capacity 14
python session03_kvcache_radix/code/radix_sim.py ABCDE ABCXY ABQRS --capacity 9
```

eviction된 노드와 이유를 노트에 적습니다. 이 명령은 RunPod에서 실행할 필요가 없습니다.

### 10.2 필수 실습 1·2·3·6

```bash
bash common/setup_pod.sh
bash common/launch.sh baseline
grep -E "Load weight end|KV Cache is allocated|max_total_num_tokens=" logs/server_baseline.log
bash common/stop.sh
bash common/launch.sh mf05 --mem-fraction-static 0.5
grep -E "KV Cache is allocated|max_total_num_tokens=" logs/server_mf05.log
bash common/stop.sh
bash common/launch.sh baseline
python3 session03_kvcache_radix/code/prefix_basics.py
python3 session03_kvcache_radix/code/prefix_sweep.py --out results/s03_prefix_sweep.csv
bash common/stop.sh
tar czf s03_$(date +%m%d).tgz results logs
```

- [ ] KV pool 실측 token 수와 Session 1 손계산을 비교했습니다.
- [ ] `cached_tokens`가 `prompt - 1`이 되는 사례를 설명할 수 있습니다.
- [ ] `results/s03_prefix_sweep.csv`에 cold/warm 결과가 모두 있습니다.

멀티턴과 LPM/FCFS는 선택 실습입니다.

### 10.3 과제 — 다음 회차 24시간 전까지

1. **Part A, GPU 없이:** 다섯 요청의 tree를 손으로 그린 뒤 아래로 검증합니다.

   ```bash
   python session03_kvcache_radix/code/radix_sim.py SYSTEMHELLO SYSTEMBYE SYSTEMHELP CHAT SYSTEMBYEBYE --capacity 16
   ```

2. **Part B, GPU:** 입력 2048에서 공유 prefix 0/1024/1536을 비교합니다.

   ```bash
   bash common/launch.sh baseline
   for SHARE in 0 1024 1536; do
     SUFFIX=$((2048 - SHARE))
     python3 common/loadgen.py --num 64 --concurrency 16 --shared-prefix-len $SHARE --input-len $SUFFIX \
       --output-len 128 --flush --tag share$SHARE --out results/s03_share.csv
   done
   bash common/stop.sh
   tar czf s03_assignment_$(date +%m%d).tgz results logs
   ```

3. **로컬 분석:** 원본 CSV의 `sharing_ratio`를 사용해 그래프를 만들고, cache hit 상한과 실제값, TTFT 개선과 throughput 개선이 다른 이유를 작성합니다.

   ```bash
   python common/plot.py results/s03_share.csv --x sharing_ratio \
     --y output_tok_per_s,ttft_ms_p50 --out figures/s03_share.png
   ```

   세 행의 `sharing_ratio`가 0, 0.5, 0.75인지 확인하고 토큰 길이를 손으로 다시 입력한 별도 CSV를 만들지 않습니다. 선택 대조군은 `s03_noradix.csv`처럼 별도 파일에 저장합니다.
4. **Part D, GPU 없이:** [코드 지도](code_map.md)의 v0.5.23 링크에서 `default_radix_cache_factory`, `_split_node`를 읽고 코드 줄을 인용합니다.
5. **Part C는 선택**이며 예산 여유가 있을 때 하나만 합니다.
6. **제출 파일:** 손 추적 그림, `s03_prefix_sweep.csv`, `s03_share.csv`, 관련 서버 로그와 `env.txt`, 그래프, 코드 리딩 답이 든 README, GPU 기록.

---

## 11. Session 4 — Admission · Retraction · Chunked Prefill

자료: [회차 안내](../session04_scheduler/README.md) · [전체 실습](../session04_scheduler/lab.md) · [과제 명세](../session04_scheduler/assignment.md)

### 11.1 수업 전

- [ ] Session 3 PR을 마감 전에 제출했습니다.
- [ ] 실습 1은 수강생이 기본으로 돌리지 않으므로 **강사가 제공한 retraction 로그**를 열어 둡니다.
- [ ] `new_token_ratio`, retraction, head-of-line blocking을 `lecture.md`에서 확인합니다.

### 11.2 필수 실습 2·4

`interference_sweep.sh`가 서버 두 개를 차례로 띄우고 끄므로 미리 `launch.sh`를 실행하지 않습니다.

```bash
bash common/setup_pod.sh
bash session04_scheduler/code/interference_sweep.sh
bash common/stop.sh
tar czf s04_$(date +%m%d).tgz results logs
```

- [ ] `chunk1024`와 `chunk1024mx` 두 조건 모두 끝났습니다.
- [ ] 실행 중 `스트리밍 중 n/16`을 보고 긴 요청이 실제로 기존 요청과 겹쳤는지 확인했습니다.
- [ ] `results/s04_interference.csv`, `s04_timeline_chunk1024.json`, `s04_timeline_chunk1024mx.json`이 있습니다.

타임라인은 다운로드 후 로컬에서 그립니다.

```bash
python session04_scheduler/code/plot_timeline.py results/s04_timeline_chunk1024.json \
  results/s04_timeline_chunk1024mx.json --out figures/s04_itl_timeline.png
```

### 11.3 과제 — 다음 회차 24시간 전까지

- **Part A, GPU 없이:** admission 손계산 과정을 모두 적습니다.
- **Part B, GPU:** 수업 16K 결과를 재사용하고 8K만 두 설정 실행합니다. 수업에서 `AGGRESSOR_AT`/`VICTIM_OUT`을 바꿨다면 같은 값을 앞에 추가합니다.

  ```bash
  RESULT_DIR="$PWD/results/s04_homework" AGGRESSOR_IN=8000 \
    bash session04_scheduler/code/interference_sweep.sh chunk1024 chunk1024mx
  tar czf s04_assignment_$(date +%m%d).tgz results logs
  ```

- **Part C, 로컬:** 원본 CSV를 손으로 붙이지 말고 분석 도구로 8K/16K를 join합니다.

  ```bash
  python session04_scheduler/code/analyze_interference.py \
    results/s04_homework/s04_interference.csv results/s04_interference.csv \
    --slo-worst-gap-ms 100 \
    --out results/s04_homework/s04_slo.csv --plot figures/s04_slo.png
  python session04_scheduler/code/plot_timeline.py \
    results/s04_timeline_chunk1024.json results/s04_timeline_chunk1024mx.json \
    --out figures/s04_itl_timeline.png
  ```

  1차 SLO는 pooled p99가 아니라 **`victim_worst_gap_ms_max ≤ 100 ms`**입니다. 위 패널에서 통과한 설정 중 가해자 TTFT가 짧은 설정을 입력 길이별로 고르고, pooled p99는 보조 지표로 비교합니다. timeline의 긴 공백은 클라이언트 SSE chunk 관찰값이므로, 그 높이를 곧바로 “chunk 하나의 prefill 시간”이라고 단정하지 않습니다. 서버 로그나 trace가 부족하면 증거의 한계를 적습니다.
- **Part D, GPU 없이:** 과제에 적힌 네 코드 위치를 읽고 인용합니다.
- **제출 파일:** `results/s04_interference.csv`, 8K/16K timeline JSON, `results/s04_homework/` 결과와 `s04_slo.csv`, 관련 서버 로그와 `env.txt`, `s04_slo.png`와 timeline 그림, README, GPU 기록.

---

## 12. Session 5 — Model Execution과 최적화

자료: [회차 안내](../session05_execution/README.md) · [전체 실습](../session05_execution/lab.md) · [과제 명세](../session05_execution/assignment.md)

### 12.1 수업 전

- [ ] Session 4 PR을 마감 전에 제출했습니다.
- [ ] CUDA graph가 GPU 연산 자체를 빠르게 하는지, launch overhead를 줄이는지 예측을 적습니다.
- [ ] 이번 회차는 재시작이 많으므로 잔액과 수업·과제 $2.5 계획을 확인합니다.

### 12.2 실습 0 준비와 필수 실습 1·2·6

서버가 떠 있다면 먼저 `bash common/stop.sh`를 실행합니다. `one_batch`는 HTTP 서버 없이 측정합니다.

```bash
bash common/setup_pod.sh
SG=$(python3 -c "import sglang, os; print(os.path.dirname(sglang.__file__))")
grep -n "class ForwardMode" -A12 "$SG/srt/model_executor/forward_batch_info.py"
grep -n "    out_cache_loc\|    extend_prefix_lens\|    seq_lens:" "$SG/srt/model_executor/forward_batch_info.py"
BS="1 16 64 128" bash session05_execution/code/onebatch_sweep.sh base
python3 session05_execution/code/onebatch_to_csv.py results/s05_onebatch.jsonl
BS="1 16 64 128" bash session05_execution/code/onebatch_sweep.sh nograph --cuda-graph-backend-decode disabled
python3 session05_execution/code/onebatch_to_csv.py results/s05_onebatch.jsonl
tar czf s05_$(date +%m%d).tgz results logs
```

- [ ] `results/s05_onebatch.jsonl`에 `base`와 `nograph`가 모두 있습니다.
- [ ] `onebatch_to_csv.py`를 두 번째 실행한 뒤 CSV에도 두 run_name이 유지되는지 확인했습니다.
- [ ] batch별 ON/OFF 비교에서 한 번에 하나의 변수만 바꿨습니다.

Attention backend, FP8, NGRAM은 선택/다른 과제 주제입니다. 기본 과제를 위해 모두 실행할 필요는 없습니다.

### 12.3 과제 — 다음 회차 24시간 전까지

기본 경로는 수업 결과 + 입력 2048의 batch 1/16 비교입니다. 새 Pod에서는 먼저 JupyterLab **Upload**로 수업에 받아 둔 `s05_onebatch.jsonl`을 `/workspace/metacode_sglang_study/results/`에 올려 두세요. 그래야 새 행이 수업 `base`, `nograph`와 같은 파일에 누적됩니다.

```bash
BS="1 16" IN=2048 bash session05_execution/code/onebatch_sweep.sh base_2k
BS="1 16" IN=2048 bash session05_execution/code/onebatch_sweep.sh nograph_2k --cuda-graph-backend-decode disabled
python3 session05_execution/code/onebatch_to_csv.py results/s05_onebatch.jsonl
tar czf s05_assignment_$(date +%m%d).tgz results logs
```

- **로컬에서:** 네 run의 ON/OFF 짝을 자동으로 맞추고 효과 그래프를 만듭니다.

  ```bash
  python session05_execution/code/compare_arms.py results/s05_onebatch.csv \
    --on base,base_2k --off nograph,nograph_2k \
    --keys input_len,output_len,batch_size --metric median_decode_latency_ms \
    --out results/s05_graph_effect.csv
  python common/plot.py results/s05_graph_effect.csv --x batch_size \
    --y effect_off_over_on --group input_len --logx --out figures/s05_graph_effect.png
  ```

  `effect_off_over_on = OFF / ON`이며 decode latency에서는 1보다 크면 graph ON이 빠릅니다. 누락·중복 짝 오류가 나면 수업 네 batch와 과제 두 batch가 모두 있는지 확인하고 임의로 행을 지우지 않습니다.
- **보고서:** 1페이지 Optimization Note를 Hypothesis → Setup → Result → Why? → Cost & Limits 순서로 작성합니다. 그래프 1개와 핵심 표 3–5행이면 충분합니다.
- **제출 파일:** 1페이지 README, `s05_onebatch.jsonl|csv`, `s05_graph_effect.csv|png`, `logs/onebatch_base*.log`, `logs/onebatch_nograph*.log`, `logs/env.txt`, GPU 기록.
- 다른 최적화를 고르려면 같은 질문에 답할 수 있을 때만 선택하고, 기본 경로와 추가 실험을 섞어 변수를 여러 개 바꾸지 않습니다.

---

## 13. Session 6 — 반복 · Profiling · 비용

자료: [회차 안내](../session06_benchmark_production/README.md) · [전체 실습](../session06_benchmark_production/lab.md) · [제출 명세](../session06_benchmark_production/assignment.md)

### 13.1 수업 전

- [ ] Session 5 PR을 마감 전에 제출했습니다.
- [ ] Session 2의 `s02_base.csv`를 찾아 둡니다. 비용 계산은 GPU 없이도 할 수 있습니다.
- [ ] 최종 프로젝트 트랙과 목표 지표를 확인합니다.

### 13.2 필수 실습 1·2·4·6

반복 측정은 seed를 **42로 고정**해 같은 prompt를 세 번 실행합니다. 실행 반복성과 workload 변동을 섞지 않기 위해서입니다.

```bash
bash common/setup_pod.sh
bash common/launch.sh rep
for i in 1 2 3; do
  python3 common/loadgen.py --num 64 --input-len 512 --output-len 256 --concurrency 16 \
    --flush --seed 42 --tag c16 --out results/s06_rep.csv
  python3 common/loadgen.py --num 256 --input-len 512 --output-len 256 --concurrency 64 \
    --flush --seed 42 --tag c64 --out results/s06_rep.csv
done
python3 session06_benchmark_production/code/repeat_stats.py results/s06_rep.csv --group tag | tee results/s06_repeat_stats.txt
bash common/stop.sh
```

**trace 기본 경로는 제공 H100 set 세 개만 비교하는 경로 B입니다.** 학생 4090의 c1과 강사 H100의 c32/c1_nograph를 섞으면 하드웨어 차이가 graph/batch 효과에 섞이므로 허용되지 않습니다.

```bash
for tag in c1 c1_nograph c32; do
  python3 session06_benchmark_production/code/trace_summary.py \
    "docs/worked-results/data/s06_${tag}-DECODE.trace.json.gz" \
    | tee "results/s06_trace_h100_${tag}.txt"
done
```

로컬 저장소에도 같은 trace가 있으므로 `docs/worked-results/data/s06_c1_nograph-DECODE.trace.json.gz`를 [Perfetto UI](https://ui.perfetto.dev)에 끌어다 놓고 스크린샷을 찍습니다. 표와 스크린샷에 **H100 80GB / SGLang 0.5.23**을 명시합니다.

**(선택) 강사가 자신의 4090 set을 요구한 경우에만** 같은 Pod에서 c1, c1_nograph, c32 세 개를 모두 만들고 요약합니다. 이 경우 제공 H100 표와 섞지 말고 별도 replication으로 보고합니다.

```bash
bash session06_benchmark_production/code/profile_decode.sh c1 1
bash session06_benchmark_production/code/profile_decode.sh c1_nograph 1 --cuda-graph-backend-decode disabled
bash session06_benchmark_production/code/profile_decode.sh c32 32
for tag in c1 c1_nograph c32; do
  python3 session06_benchmark_production/code/trace_summary.py "profiles/${tag}" --stage decode \
    | tee "results/s06_trace_${tag}.txt"
done
```

정리:

```bash
bash common/stop.sh
tar czf s06_$(date +%m%d).tgz results logs
```

- [ ] `.tgz`를 다운로드하고 Terminate했습니다.
- [ ] 비교한 세 trace가 **모두 제공 H100 set** 또는 **모두 자신의 같은 4090 Pod set**입니다.
- [ ] 자신의 4090 set을 만들었다면 `profiles/c1_nograph/run.*/`의 trace도 **따로** 다운로드했습니다. 기본 `.tgz`에는 `profiles/`가 없습니다.
- [ ] Perfetto 스크린샷과 각 set의 GPU·SGLang 버전을 기록했습니다.

**비용 계산은 결과 다운로드 후 로컬에서 합니다.** 아래 경로는 [학생 제출 가이드 §2](student_submission_guide.md)의 권장 구조로 Session 2 과제 결과를 푼 예입니다. `RATE=0.59`도 예시이므로 **본인 Deploy Summary의 시간당 단가로 바꿉니다.**

```bash
cd ~/study/metacode_sglang_study
source .venv/Scripts/activate
S02_CSV=~/Downloads/runpod/session02/assignment/results/s02_base.csv
test -f "$S02_CSV"
RATE=0.59
mkdir -p results
python session06_benchmark_production/code/cost_calc.py "$S02_CSV" --usd-per-hour "$RATE" \
  --throughput output_throughput --load max_concurrency --slo p95_ttft_ms=500 --slo p95_itl_ms=50 \
  | tee results/s06_cost_base.txt
python session06_benchmark_production/code/cost_calc.py "$S02_CSV" --usd-per-hour "$RATE" \
  --throughput output_throughput --load max_concurrency --slo p95_ttft_ms=500 --slo p95_itl_ms=50 --utilization 0.3 \
  | tee results/s06_cost_base_util03.txt
```

### 13.3 Session 6 제출과 최종 프로젝트

Session 6 실습 결과는 `submissions/session06/<github-id>/README.md`에 다음을 넣습니다.

1. `repeat_stats.py` 출력과 이전 주장 중 다시 봐야 할 것 1개.
2. trace summary 3개(c1, c32, c1_nograph), Perfetto 스크린샷 1장, 관찰 3줄과 각 set의 GPU·SGLang 버전. **H100 set과 4090 set을 섞지 않습니다.**
3. SLO를 지키는 최저 $/1M tokens와 설정 또는 SLO를 넘은 지표.

Session 6 실습 결과 마감은 강사 공지를 따릅니다. **최종 PR은 Session 8 발표 시작 24시간 전**이며 일반 과제의 “다음 회차” 규칙과 다릅니다.

### 13.4 최종 프로젝트로 이동

- [일정·채점·제출 기준](../session06_benchmark_production/final_project.md)
- [트랙별 실행 명령](../final_projects/README.md)
- [보고서 템플릿](../final_projects/submission_template.md)

5주차에는 로컬 mock과 짧은 GPU baseline, 6주차에는 baseline과 **자기 후보 최소 하나**를 비교하고 `milestones.md`를 갱신합니다. 제공 config 중 winner만 고르는 것으로 끝내지 않습니다. 7주차에는 같은 seed 3회+stress+분석+보고서+clean reproduction을 동결하고, 8주차에는 발표 리허설과 최종 PR을 합니다. 허용 flag만 사용하고 raw `text`·`output_sha256`의 무결성과 run·summary의 `output_mismatch_count`, `output_comparisons`, `output_match_percent`를 확인합니다. text mismatch는 numerical-divergence 증거로 보고하며 exact equality나 품질 동등성을 주장하지 않습니다.

제출 경로는 `submissions/final/<github-id>/`이며 `README.md`, `milestones.md`, `run.sh`, custom config JSON, `results/`, `figures/`, GPU 기록이 필요합니다. 큰 trace는 PR에 올리지 않고 재현 명령과 요약을 남깁니다.

---

## 14. Windows와 실행 환경 문제 해결

### 14.1 Git/Python/venv

| 증상 | 해결 순서 |
|---|---|
| `git: command not found` | Git Bash를 닫고 다시 엽니다. 시작 메뉴에서 Git Bash가 없다면 Git for Windows 설치를 확인합니다. PowerShell에서 `where.exe git`으로 확인하고, 기본 설치 경로 `C:\Program Files\Git\cmd`가 PATH에 있는지 **시작 → Edit environment variables for your account → Path**에서 확인합니다. |
| `python: command not found` 또는 Microsoft Store가 열림 | `py list`, `pymanager list`를 시도합니다. 설치가 안 됐다면 §3을 실행하고, **시작 → Manage app execution aliases**에서 `Python (default)`를 껐다가 켭니다. PATH에 `%UserProfile%\AppData\Local\Microsoft\WindowsApps`가 있는지 확인합니다. Python 공식 문제 해결 순서와 같습니다.[7] |
| `py`가 예전 launcher 오류를 냄 | `pymanager`가 동작하는지 확인합니다. **Installed apps → Python launcher**가 예전 버전이면 공식 안내에 따라 제거를 검토합니다. 다른 팀 프로젝트가 그 launcher에 의존하는지 먼저 확인합니다. |
| `source .venv/bin/activate`에서 파일 없음 | Windows venv는 `source .venv/Scripts/activate`입니다.[20] |
| `python`은 되는데 `.venv`가 아님 | `deactivate` 후 저장소 루트에서 다시 활성화하고 `python -c "import sys; print(sys.executable)"` 확인. |
| pip로 설치했는데 패키지가 없음 | `pip install` 대신 **`python -m pip install ...`**을 사용합니다. `python -m pip show requests matplotlib pandas`로 같은 환경에 있는지 확인합니다. |

### 14.2 패키지·줄바꿈·네트워크

| 증상 | 해결 순서 |
|---|---|
| `ModuleNotFoundError: matplotlib` | `source .venv/Scripts/activate` → `python -m pip install matplotlib pandas` → `python -c "import matplotlib; print(matplotlib.__version__)"`. Pod에서는 `bash common/setup_pod.sh`를 다시 실행합니다. |
| shell 스크립트에서 `^M`, `\r: command not found` | Git Bash에서 `git config --global core.autocrlf true`를 확인합니다. 이미 만든 변경을 임의 변환하지 말고 `git diff`를 확인한 뒤 `git add --renormalize .`로 커밋 대상 줄바꿈을 정규화합니다. Pod에서 직접 받은 원본 `.sh`는 Windows 편집기로 저장하지 않습니다. |
| GitHub/pip에서 프록시 오류 | 회사/학교 네트워크의 프록시 주소를 관리자에게 확인합니다. 필요하면 현재 Git Bash에만 `export HTTPS_PROXY="http://<proxy-host>:<port>"`를 설정하고 `git ls-remote upstream`를 테스트합니다. 주소를 저장소에 커밋하지 않습니다. |
| `SSL certificate verify failed` | `python -m pip install --upgrade pip certifi requests` 후 재시도합니다. 회사 인증서가 필요하면 관리자에게 요청합니다. **`git config http.sslVerify false`나 `--trusted-host`로 검증을 끄지 않습니다.** |
| 방화벽/네트워크가 자주 끊김 | VPN이나 모바일 hotspot 등 별도 네트워크가 허용되는지 관리자에게 확인합니다. 진행 중이던 측정의 완료 여부는 결과 수와 로그로 확인하고, 성공한 것으로 추정하지 않습니다. |

### 14.3 mock 서버와 포트

`OSError: [WinError 10048]` 또는 `Address already in use`이면 30000번 포트를 다른 프로그램이 쓰고 있습니다. 가장 간단한 진단 경로는 **로컬 mock만 30001로 바꾸는 것**입니다. 아래를 같은 Git Bash에서 실행하면 client도 `PORT`를 읽습니다.

```bash
export PORT=30001
python common/mock_server.py --port "$PORT" > mock_server.log 2>&1 &
MOCK_PID=$!
python -c 'from common.client import wait_ready; wait_ready(timeout=10)'
python common/client.py --input-len 128
kill "$MOCK_PID"
unset PORT
```

RunPod에서 같은 오류가 나면 포트를 바꾸기 전에 `bash common/stop.sh`로 이전 서버를 정리합니다.

### 14.4 서버·OOM·연결 끊김

| 증상 | 해결 순서 |
|---|---|
| `launch.sh`가 오래 대기 | 다른 Web Terminal에서 `tail -f logs/server_<tag>.log`를 봅니다. weight 로딩/CUDA graph/JIT인지, 실제 traceback인지 구분합니다. `Ctrl-C`로 tail만 끄고 서버를 중복 launch하지 않습니다. |
| 이전 실행 기록이 남아 있다는 오류 | `bash common/stop.sh` → `nvidia-smi` → 필요한 로그를 보관한 뒤 다시 launch. |
| `CUDA out of memory` | 서버/다른 python 프로세스를 종료하고 `nvidia-smi`로 확인합니다. 수업에 없는 모델·메모리 플래그를 임의로 바꾼 결과를 기본 결과와 비교하지 않습니다. 로그를 첨부해 강사에게 문의합니다. |
| Web Terminal이 끊김 | 다시 접속 → 저장소 이동 → `tail -n 80 logs/server_<tag>.log`, `nvidia-smi` 확인. nohup 서버는 남을 수 있지만 foreground sweep은 중단됐을 수 있습니다. 완료된 요청 수를 보고 미완료 실행만 새 출력 경로로 다시 합니다. |
| CSV에 예상보다 많은 행 | 같은 파일에 여러 실행이 append됐을 수 있습니다. tag/run_name/시간으로 실제 실행을 구분하고 새 파일로 다시 실행합니다. 잘못된 행을 조용히 지우지 말고 README에 기록합니다. |
| 결과를 Terminate 전에 못 받음 | 삭제된 Volume Disk는 복구할 수 없습니다. 다음부터 **다운로드 → `tar -tzf` 확인 → Terminate** 순서를 지킵니다. |

## Sources

[1] https://git-scm.com/book/en/v2/Getting-Started-First-Time-Git-Setup — Git - First-Time Git Setup
[2] https://git-scm.com/book/en/v2/Customizing-Git-Git-Configuration — Git - Git Configuration
[7] https://docs.python.org/3/using/windows.html — 4. Using Python on Windows
[19] https://git-scm.com/install/windows — Git - Install for Windows
[20] https://docs.python.org/3/library/venv.html — venv — Creation of virtual environments
[21] https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/working-with-forks/fork-a-repo — 🐴 Fork a repository - GitHub Docs
[22] https://docs.github.com/en/repositories/creating-and-managing-repositories/cloning-a-repository — 🐴 Cloning a repository - GitHub Docs
