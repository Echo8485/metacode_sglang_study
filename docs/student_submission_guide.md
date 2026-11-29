# 학생 과제 제출 가이드 — 결과 정리 · branch · PR

이 문서는 Windows Git Bash에서 **다운로드한 RunPod 결과를 본인 fork에 커밋하고 원본 저장소에 Pull Request(PR)하는 한 가지 기본 경로**입니다. Git/Python 설치는 [Windows 수강생 가이드](windows_student_guide.md), 결과 다운로드는 [RunPod 가이드](runpod_guide.md)를 먼저 마치세요.

> **마감:** Session 1–5는 **다음 회차 시작 24시간 전까지 PR 생성**입니다. Session 6 실습 결과는 강사 공지를 따르고, **최종 프로젝트 PR은 Session 8 발표 시작 24시간 전**입니다. PR을 만들어 두면 이후 피드백 수정도 같은 브랜치로 계속 제출할 수 있습니다.

## 1. 제출 구조와 공통 규칙

```text
submissions/sessionNN/<github-id>/
├── README.md          # templates/report_template.md 기반
├── results/           # CSV, JSON, JSONL 등 원시 결과
├── logs/              # env.txt와 관련 서버/벤치마크 로그
├── figures/           # PNG 그래프, 다이어그램, Perfetto 스크린샷
├── code/              # 직접 고치거나 새로 쓴 코드가 있을 때만
└── gpu_usage_log.csv  # 실제 Pod 사용 시간과 비용
```

- [ ] 그래프만 제출하지 않고 **그래프를 만든 원시 CSV/JSONL과 `logs/env.txt`**를 함께 제출합니다.
- [ ] 실행 명령, GPU, 모델, SGLang 버전, 바꾼 변수와 고정한 변수를 README에 적습니다.
- [ ] **50 MB를 넘는 파일은 올리지 않습니다.** 큰 trace는 요약·스크린샷·재현 명령으로 대체합니다.
- [ ] RunPod API key, Hugging Face token, GitHub token, 비밀번호, `.env`, 개인키를 커밋하지 않습니다.
- [ ] 다른 학생의 결과를 참고하면 GitHub ID와 사용한 범위를 README에 밝힙니다.
- [ ] 예시 결과나 mock 결과를 본인 GPU 측정값처럼 넣지 않습니다. mock은 폴더명과 README에 `mock`을 명시합니다.

최종 프로젝트는 같은 규칙을 `submissions/final/<github-id>/`에 적용하고 [프로젝트 제출 기준](../session06_benchmark_production/final_project.md)을 우선합니다.

---

## 2. 다운로드한 결과 압축 풀기

수업과 과제를 같은 폴더에 풀면 서로 다른 실행이 섞입니다. 아래는 **Session 1 수업 결과 `s01_1201.tgz`**의 예입니다. `GITHUB_ID`, `NN`, 파일명을 실제 값으로 바꿉니다.

```bash
GITHUB_ID="<github-id>"
NN="01"
SESSION="session${NN}"
ARCHIVE=~/Downloads/s01_1201.tgz
UNPACK=~/Downloads/runpod/${SESSION}/lab
REPO=~/study/metacode_sglang_study
mkdir -p "$UNPACK"
tar -xzf "$ARCHIVE" -C "$UNPACK"
find "$UNPACK" -maxdepth 2 -type f
```

과제 결과는 `UNPACK=~/Downloads/runpod/${SESSION}/assignment`처럼 **다른 폴더**에 풉니다. 두 결과를 제출 폴더에서 합칠 때도 파일명의 tag가 겹치지 않는지 확인합니다.

확인 사항:

- [ ] `results/` 안에 필요한 CSV/JSON/JSONL이 보입니다.
- [ ] `logs/env.txt`가 존재하고 GPU, driver, SGLang, PyTorch, CUDA, 모델을 포함합니다.
- [ ] `figures/`가 비어 있으면 로컬에서 그래프를 만들면 됩니다.
- [ ] `.tgz` 자체는 제출 폴더에 복사하지 않습니다.

---

## 3. 과제 브랜치 만들기

매 회차 **원본 최신 main에서 새 브랜치 하나**를 만듭니다. `NN`은 `01`부터 `06`까지 두 자리로 맞춥니다.

```bash
cd ~/study/metacode_sglang_study
git switch main
git fetch upstream
git merge --ff-only upstream/main
git switch -c hw/s01-<github-id>
```

`hw/s01-<github-id>`에는 실제 ID를 넣고, 다음 회차에는 `hw/s02-<github-id>`처럼 바꿉니다.

- `merge --ff-only`가 실패하면 `reset --hard`, `clean -fd`, 강제 push로 덮어쓰지 말고 `git status`와 `git log --oneline --graph -10`을 강사에게 보여 주세요.
- 같은 과제를 수정하는 중이라면 새 브랜치를 만들지 말고 `git switch hw/s01-<github-id>`로 기존 브랜치에 들어갑니다.
- 제출 파일은 이 브랜치에서만 수정합니다. `main`에 직접 커밋하지 않습니다.

---

## 4. 결과를 제출 폴더에 복사하기

### 4.1 폴더와 README 준비

§2의 변수가 남아 있는 같은 Git Bash라고 가정합니다. 새 창이라면 `GITHUB_ID`, `SESSION`, `UNPACK`을 다시 설정하세요.

```bash
cd ~/study/metacode_sglang_study
DEST="submissions/${SESSION}/${GITHUB_ID}"
mkdir -p "$DEST"/{results,logs,figures,code}
cp templates/report_template.md "$DEST/README.md"
cp templates/gpu_usage_log.csv "$DEST/gpu_usage_log.csv"
```

### 4.2 원시 결과와 로그 복사

```bash
cp -r "$UNPACK/results/." "$DEST/results/"
cp -r "$UNPACK/logs/." "$DEST/logs/"
if [ -d "$UNPACK/figures" ]; then
  cp -r "$UNPACK/figures/." "$DEST/figures/"
fi
```

과제 Pod 결과도 필요하면 `UNPACK`을 과제 압축 해제 폴더로 바꿔 같은 명령을 실행합니다. 단, 아래를 반드시 확인합니다.

- [ ] 이번 회차와 관련 없는 이전 Pod 결과는 제외했습니다.
- [ ] `logs/env.txt`가 덮어써지지 않았습니다. 수업/과제 환경이 다륾나면 `env_lab.txt`, `env_assignment.txt`처럼 구분하고 README에서 각 실행과 연결합니다.
- [ ] 같은 tag 로그를 덮어쓴 실행이 있다면 최종 로그가 어떤 실행인지 README에 적습니다.
- [ ] `profiles/`, 큰 trace, `.tgz`, `.venv`, mock 전용 결과는 제외했습니다.

### 4.3 로컬 그래프와 코드

로컬 그래프는 `.venv`에서 만든 뒤 제출 폴더의 `figures/`에 저장합니다. 예:

```bash
cd ~/study/metacode_sglang_study
source .venv/Scripts/activate
python common/plot.py "$DEST/results/s02_base.csv" \
  --x max_concurrency --y output_throughput,p95_ttft_ms,median_itl_ms \
  --logx --out "$DEST/figures/s02_concurrency.png"
```

이것은 Session 2 예시이며, 각 회차 `assignment.md`가 요구하는 축과 지표를 우선합니다. 직접 수정한 코드가 있을 때만 해당 파일을 `code/`에 복사하고, 원본 대비 변경점과 실행 명령을 README에 적습니다.

### 4.4 README와 GPU 기록 작성

`DEST/README.md`를 열어 다음을 채웁니다.

1. 해당 회차 `assignment.md`의 모든 Part와 질문.
2. `logs/env.txt` 내용을 그대로 붙인 실험 환경.
3. 실행 전 숫자 예측, 고정한 조건, 바꾼 조건, warm-up/반복 횟수.
4. 원시 결과를 가리키는 표와 그림. 그림 경로는 README 기준으로 `figures/파일명.png`입니다.
5. I expected / I changed / I measured / I found와 한계.
6. `gpu_usage_log.csv`의 템플릿 예시 행을 **본인 실제 기록으로 교체**합니다. Deploy Summary 단가와 Billing 실제 비용을 적고, 추정값은 추정이라고 표시합니다.

제출 전 링크 확인:

```bash
find "$DEST" -maxdepth 2 -type f
```

README에 링크한 파일이 목록에 실제로 있어야 합니다.

---

## 5. 회차별 최소 제출물

아래는 기본 실험 경로의 점검표입니다. 선택 실험을 했다면 관련 원시 결과도 추가합니다. 정확한 보고서 문항은 각 `assignment.md`가 우선입니다.

| 회차 | 꼭 들어갈 원시 결과와 근거 | README/그림 |
|---|---|---|
| **S01** | `s01_manual.csv`, **`s01_hf.csv`**, `s01_sglang.csv`, `s01_ttft_vs_inlen.csv`, `server_s01_compare.log`, `env.txt`, `results/s01_plots/`의 CSV 2개 | KV/roofline 계산 과정, batch 처리량/makespan과 입력 길이–응답 시작 그래프, 측정 범위를 구분한 해석 |
| **S02** | 초기·확장·반복의 `s02_*.jsonl|csv`, `s02_open.jsonl|csv`, 전용 서버 로그와 요약, `env.txt` | 마지막 통과점·첫 실패점의 3회 판정, open-loop 표, 그래프 2장, 아키텍처 다이어그램 |
| **S03** | `s03_prefix_sweep.csv`, `s03_share.csv`, 관련 서버 로그와 `env.txt` | radix 손 추적 그림과 시뮬레이터 비교, `sharing_ratio` 그래프, 코드 리딩 답 |
| **S04** | `s04_interference.csv`, 8K/16K timeline JSON, `results/s04_homework/`, `s04_slo.csv`, 관련 서버 로그와 `env.txt` | admission 계산, **worst-gap max 1차 SLO**와 pooled p99 비교, timeline, 추천 설정 |
| **S05** | `s05_onebatch.jsonl|csv`, `s05_graph_effect.csv`, `onebatch_base*.log`, `onebatch_nograph*.log`, `env.txt` | **1페이지** Optimization Note, `s05_graph_effect.png`와 핵심 표, 비용/한계 |
| **S06** | `s06_rep.csv`, `s06_repeat_stats.txt`, trace summary 3개, 비용 계산 근거 CSV와 출력, `env.txt` | 반복 노이즈 재평가, Perfetto 스크린샷 1장과 관찰 3줄, 최저 $/1M tokens 설정 |
| **Final** | `milestones.md`, `manifest.json`, `runs.csv`, 요청별 `text`/`output_sha256`이 있는 raw 결과, `summary.csv`, 근거 로그, `run.sh`, custom config JSON, clean reproduction 결과 | [프로젝트 템플릿](../final_projects/submission_template.md), `summary.png`와 stress 비교, 자기 후보와 실패한 시도, GPU 기록 |

S06의 큰 `*.trace.json.gz`는 제출하지 않습니다. trace를 만든 명령, GPU·SGLang 버전, 요약, 스크린샷을 제출합니다. **비교하는 c1·c32·c1_nograph는 모두 제공 H100 set이거나 모두 자신의 같은 4090 Pod set이어야 하며 두 출처를 섞지 않습니다.**

---

## 6. 커밋 전에 비밀정보와 파일 크기 검사

저장소 루트에서 `DEST`가 설정된 상태로 실행합니다.

### 6.1 제출 폴더만 stage

```bash
git status --short
git add -- "$DEST"
git status --short
git diff --cached --stat
git diff --cached
```

`git diff --cached`에서 다음을 눈으로 확인합니다.

- [ ] 다른 회차나 수업 원본 파일이 함께 변경되지 않았습니다.
- [ ] 결과 숫자와 그래프가 실제 본인 실행입니다.
- [ ] 이메일 주소 외에 계정 ID, 결제 정보, 개인정보가 불필요하게 들어가지 않았습니다.
- [ ] 명령 예시에 실제 token이나 key를 붙여 넣지 않았습니다.

### 6.2 자동 검색과 50 MB 확인

```bash
git grep --cached -I -n -E '(RUNPOD_API_KEY|HF_TOKEN|OPENAI_API_KEY|github_pat_|ghp_|BEGIN [A-Z ]*PRIVATE KEY)' -- "$DEST" || true
find "$DEST" -type f -size +50M -print
```

- 첫 명령에서 실제 비밀값이 보이면 **커밋하지 않고** 파일에서 제거합니다. 이미 다른 곳에 노출했다면 해당 서비스에서 키를 폐기하고 새로 발급합니다.
- 두 번째 명령에 파일이 보이면 제출에서 제외하고 README에 재현 명령을 적습니다. 로그는 `gzip -9 파일경로`로 압축한 뒤 다시 크기를 확인할 수 있습니다.
- 검사 명령이 아무것도 출력하지 않았다고 해서 모든 비밀정보를 보장하지는 않으므로 §6.1의 diff 확인도 필요합니다.

---

## 7. commit, push, PR

### 7.1 Commit

```bash
git commit -m "[S01] <이름> 과제 제출"
git status --short
git log -1 --oneline
```

`S01`과 제목은 회차에 맞게 바꿉니다. 커밋 후에도 `status`에 제출 폴더의 untracked 파일이 남아 있으면 필요한 파일이 빠뜨려지지 않았는지 확인합니다.

### 7.2 본인 fork에 push

```bash
git push -u origin hw/s01-<github-id>
```

Git for Windows의 **Git Credential Manager**가 처음에 브라우저 로그인 창을 열면 본인 GitHub 계정으로 로그인하고 권한을 승인합니다. GitHub는 HTTPS Git 작업에 GCM 사용을 권장하며, 로그인 정보는 Windows credential manager에 보관됩니다.[47]

- **GitHub 비밀번호나 Personal Access Token을 명령어·URL·README에 붙여 넣지 않습니다.**
- RunPod에는 GitHub 인증을 설정하지 않습니다. 결과를 로컬로 가져온 뒤 이 절차를 로컬에서 실행합니다.
- `origin`이 본인 fork인지 `git remote -v`로 다시 확인합니다.

### 7.3 원본 저장소에 Pull Request

1. 브라우저에서 `https://github.com/<github-id>/metacode_sglang_study`를 엽니다.
2. 방금 push한 브랜치의 **Compare & pull request**가 보이면 클릭합니다. 보이지 않으면 **Pull requests → New pull request → compare across forks**를 클릭합니다.
3. 다음 네 항목을 확인합니다.
   - **base repository:** `mlleo/metacode_sglang_study`
   - **base:** `main`
   - **head repository:** `<github-id>/metacode_sglang_study`
   - **compare:** `hw/s01-<github-id>`
4. 제목을 `[S01] <이름> 과제`로 입력합니다. 회차에 맞게 `S02` 등으로 바꿉니다. 최종 프로젝트는 브랜치와 제출 경로를 `final`에 맞추고 제목을 **`[FINAL] <이름> 최종 프로젝트`**로 합니다.
5. 본문에 다음을 적습니다.
   - 제출 회차와 GitHub ID
   - GPU와 모델
   - 실행한 필수 Part
   - 선택 실험 여부
   - 확인이 필요한 문제나 강사에게 묻고 싶은 점
6. **Create pull request**를 클릭합니다. fork에서 원본으로 PR을 만드는 공식 절차입니다.[23]
7. PR의 **Files changed**에서 제출 폴더만 변경됐고 비밀정보와 50 MB 초과 파일이 없는지 다시 확인합니다.

### 7.4 피드백 수정

같은 브랜치에서 파일을 고친 뒤:

```bash
git add -- "$DEST"
git diff --cached
git commit -m "[S01] 피드백 반영"
git push
```

새 PR을 만들지 않습니다. 같은 브랜치에 push하면 기존 PR이 갱신됩니다. 마감 직전 첫 PR을 만드는 대신, 초안 PR을 일찍 만들고 완성도를 높여도 됩니다.

---

## 8. 최종 PR 체크리스트

- [ ] 올바른 제출 경로 `submissions/sessionNN/<github-id>/`입니다.
- [ ] README가 해당 회차의 모든 필수 문항에 답합니다.
- [ ] 원시 결과, `logs/env.txt`, 그래프, 실행 명령이 서로 연결됩니다.
- [ ] mock/제공 데이터/다른 GPU 결과와 본인 RTX 4090 결과를 구분했습니다.
- [ ] `gpu_usage_log.csv`에 실제 시작·종료·단가·비용을 기록했습니다.
- [ ] 큰 trace와 `.tgz`, `.venv`, 비밀정보가 없습니다.
- [ ] base는 원본 `mlleo/metacode_sglang_study:main`, compare는 내 fork의 과제 브랜치입니다.
- [ ] Session 1–5는 다음 회차 시작 24시간 전까지, 최종 프로젝트는 Session 8 발표 시작 24시간 전까지 PR을 생성했습니다.

## Sources

[23] https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/proposing-changes-to-your-work-with-pull-requests/creating-a-pull-request-from-a-fork — Creating a pull request from a fork - GitHub Docs
[47] https://docs.github.com/en/get-started/git-basics/caching-your-github-credentials-in-git — Caching your GitHub credentials in Git
