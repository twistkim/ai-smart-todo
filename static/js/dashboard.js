// static/js/dashboard.js
// 메인 대시보드 페이지(/index) 전용 스크립트

const API_BASE = ""; // 같은 도메인 기준

function $(selector) {
  return document.querySelector(selector);
}

function getToken() {
  return localStorage.getItem("access_token");
}

function setToken(token) {
  if (token) {
    localStorage.setItem("access_token", token);
  } else {
    localStorage.removeItem("access_token");
  }
}

// ✅ 프로젝트 목록 캐시 (대시보드 + 모달에서 같이 사용)
let PROJECTS_CACHE = [];

// ✅ 직전 AI 분석으로 생성된 MeetingRecord ID
let LAST_AI_MEETING_ID = null;

// ✅ 전체 할 일 캐시 (리스트 + 달력에서 함께 사용)
let ALL_TASKS = [];

// ✅ 달력 현재 연/월 및 선택된 날짜 상태
let currentYear = null;
let currentMonth = null;
let selectedDate = null; // 'YYYY-MM-DD' 또는 null
let SUBSCRIPTIONS_CACHE = []; // 마이페이지 - 구독 목록 캐시

/**
 * Google OAuth 콜백에서 /index#token=... 으로 넘어오는 경우
 * 해시에서 토큰을 꺼내서 localStorage에 저장하고, 주소창 해시 제거.
 */
function consumeTokenFromHash() {
  const hash = window.location.hash || "";
  const prefix = "#token=";

  if (hash.startsWith(prefix)) {
    const token = decodeURIComponent(hash.slice(prefix.length));
    if (token) {
      setToken(token);
      // 해시 제거
      history.replaceState(
        null,
        "",
        window.location.pathname + window.location.search
      );
      return true;
    }
  }
  return false;
}

/**
 * 공통 에러 핸들링: 401이면 로그인 페이지로 돌려보냄
 */
function handleAuthError(status) {
  if (status === 401 || status === 403) {
    setToken(null);
    window.location.href = "/";
    return true;
  }
  return false;
}

/**
 * 프로젝트 select 박스를 채운다 (AI 모달용)
 */
function populateProjectSelect(selectedId) {
  const sel = $("#ai-project-select");
  if (!sel) return;

  sel.innerHTML = '<option value="">선택 안 함</option>';

  PROJECTS_CACHE.forEach((p) => {
    const opt = document.createElement("option");
    opt.value = String(p.id);
    opt.textContent = p.title;
    if (selectedId && Number(selectedId) === Number(p.id)) {
      opt.selected = true;
    }
    sel.appendChild(opt);
  });
}

/**
 * 메인 새 할 일 모달의 프로젝트 select 박스를 채운다
 */
function populateTaskProjectSelect(selectedId) {
  const sel = $("#task-project-select");
  if (!sel) return;

  sel.innerHTML = '<option value="">기본 프로젝트</option>';

  PROJECTS_CACHE.forEach((p) => {
    const opt = document.createElement("option");
    opt.value = String(p.id);
    opt.textContent = p.title;
    if (selectedId && Number(selectedId) === Number(p.id)) {
      opt.selected = true;
    }
    sel.appendChild(opt);
  });
}

/**
 * /auth/me, /projects, /tasks 불러와서 대시보드 채우기
 */
async function loadDashboard() {
  const token = getToken();
  if (!token) {
    window.location.href = "/";
    return;
  }

  const headers = {
    Authorization: `Bearer ${token}`,
  };

  try {
    // 1) 유저 정보 (향후 활용 가능)
    const meRes = await fetch(`${API_BASE}/auth/me`, { headers });
    if (handleAuthError(meRes.status)) return;

    if (meRes.ok) {
      // const me = await meRes.json();
      // TODO: 필요하면 상단에 사용자 이름 표시
    }

    // 2) 프로젝트 목록
    const projectListEl = $("#project-list");
    if (projectListEl) {
      projectListEl.innerHTML = "";
    }

    const projectRes = await fetch(`${API_BASE}/projects/`, { headers });
    if (handleAuthError(projectRes.status)) return;

    if (projectRes.ok) {
      const projects = await projectRes.json();

      // ✅ 캐시에 저장
      PROJECTS_CACHE = projects || [];
      // ✅ 모달 select에도 반영 (AI 모달 + 새 할 일 모달)
      populateProjectSelect();
      // ✅ 새 일정 모달 select에도 반영
      populateTaskProjectSelect();

      if (projectListEl) {
        if (!projects.length) {
          projectListEl.innerHTML =
            '<p class="text-xs text-slate-500">아직 생성된 프로젝트가 없습니다.</p>';
        } else {
          projects.forEach((p) => {
            const div = document.createElement("div");
            div.className =
              "flex items-center justify-between rounded-md border border-slate-100 px-3 py-2";
            div.innerHTML = `
              <div class="flex items-center space-x-2">
                <span class="inline-block h-2 w-2 rounded-full" style="background-color: ${
                  p.color || "#4f46e5"
                }"></span>
                <span class="text-xs font-medium text-slate-800">${p.title}</span>
              </div>
              <span class="text-[10px] text-slate-400">ID: ${p.id}</span>
            `;
            projectListEl.appendChild(div);
          });
        }
      }
    } else {
      if (projectListEl) {
        projectListEl.innerHTML =
          '<p class="text-xs text-red-500">프로젝트를 불러오지 못했습니다.</p>';
      }
    }

    // 3) 할 일 목록
    await loadTasks(headers);
  } catch (err) {
    console.error("대시보드 로딩 중 오류:", err);
  }
}

/**
 * 할 일 목록 로딩 + 통계/달력/리스트 갱신
 */
async function loadTasks(headers) {
  try {
    const res = await fetch(`${API_BASE}/tasks/`, { headers });
    if (handleAuthError(res.status)) return;

    if (!res.ok) {
      ALL_TASKS = [];
      renderTaskList();
      updateTaskStats();
      return;
    }

    const tasks = await res.json();
    ALL_TASKS = tasks || [];

    // 리스트 + 통계 + 달력 갱신
    renderTaskList();
    updateTaskStats();
    renderCalendar(ALL_TASKS);
  } catch (err) {
    console.error("할 일 로딩 중 오류:", err);
    ALL_TASKS = [];
    renderTaskList();
    updateTaskStats();
  }
}

/**
 * 할 일 리스트 렌더링 (선택된 날짜 필터 적용)
 */
function renderTaskList() {
  const taskListEl = $("#task-list");
  if (!taskListEl) return;

  taskListEl.innerHTML = "";

  let tasksToShow = ALL_TASKS;

  if (selectedDate) {
    tasksToShow = ALL_TASKS.filter(
      (t) => t.due_date && t.due_date === selectedDate
    );
  }

  if (!tasksToShow.length) {
    taskListEl.innerHTML = selectedDate
      ? '<p class="text-xs text-slate-500">선택된 날짜에 등록된 할 일이 없습니다.</p>'
      : '<p class="text-xs text-slate-500">등록된 할 일이 없습니다.</p>';
    return;
  }

  tasksToShow.forEach((t) => {
    const div = document.createElement("div");
    div.className =
      "flex items-center justify-between rounded-xl border border-slate-100 bg-white px-3 py-3";

    div.innerHTML = `
      <div class="min-w-0">
        <p class="truncate text-sm font-medium text-slate-900">
          ${t.title}
        </p>
        <p class="mt-0.5 truncate text-[11px] text-slate-500">
          ${t.description || ""}
        </p>
        ${
          t.due_date
            ? `<p class="mt-0.5 text-[11px] text-slate-400">마감일: ${t.due_date}</p>`
            : ""
        }
      </div>
      <div class="ml-3 flex flex-col items-end gap-1 shrink-0">
        <span class="text-[11px] ${
          t.is_completed ? "text-emerald-600" : "text-indigo-600"
        }">
          ${t.is_completed ? "완료" : "진행중"}
        </span>
        <div class="flex gap-1">
          <button
            type="button"
            class="task-edit-btn rounded-md border border-slate-200 px-2 py-0.5 text-[11px] text-slate-600 hover:bg-slate-50"
          >
            수정
          </button>
          <button
            type="button"
            class="task-date-btn rounded-md border border-slate-200 px-2 py-0.5 text-[11px] text-slate-600 hover:bg-slate-50"
          >
            날짜
          </button>
          <button
            type="button"
            class="task-delete-btn rounded-md border border-red-200 px-2 py-0.5 text-[11px] text-red-600 hover:bg-red-50"
          >
            삭제
          </button>
        </div>
      </div>
    `;

    const editBtn = div.querySelector(".task-edit-btn");
    if (editBtn) {
      editBtn.addEventListener("click", () => openEditTaskDialog(t));
    }

    const dateBtn = div.querySelector(".task-date-btn");
    if (dateBtn) {
      dateBtn.addEventListener("click", () => openChangeDateDialog(t));
    }

    const deleteBtn = div.querySelector(".task-delete-btn");
    if (deleteBtn) {
      deleteBtn.addEventListener("click", () => handleDeleteTask(t));
    }

    taskListEl.appendChild(div);
  });
}

/**
 * 통계 카드 업데이트 (전체 기준)
 */
function updateTaskStats() {
  const totalTasks = ALL_TASKS.length;
  let openTasks = 0;

  ALL_TASKS.forEach((t) => {
    if (!t.is_completed) openTasks += 1;
  });

  const totalEl = $("#stat-total-tasks");
  const openEl = $("#stat-open-tasks");
  if (totalEl) totalEl.textContent = String(totalTasks);
  if (openEl) openEl.textContent = String(openTasks);
}

/**
 * 달력 렌더링
 */
function renderCalendar(tasks) {
  const grid = $("#calendar-grid");
  if (!grid) return;

  const monthLabel = $("#calendar-current-month");
  const selectedLabel = $("#calendar-selected-label");

  const today = new Date();

  if (currentYear === null || currentMonth === null) {
    currentYear = today.getFullYear();
    currentMonth = today.getMonth(); // 0 ~ 11
  }

  const year = currentYear;
  const month = currentMonth;

  grid.innerHTML = "";

  // 상단 월 라벨
  if (monthLabel) {
    monthLabel.textContent = `${year}년 ${month + 1}월`;
  }

  // 선택된 날짜 라벨
  if (selectedLabel) {
    selectedLabel.textContent = selectedDate
      ? `선택된 날짜: ${selectedDate}`
      : "선택된 날짜: 전체";
  }

  // 날짜별 할 일 개수 맵
  const taskCountMap = {};
  (tasks || []).forEach((t) => {
    if (t.due_date) {
      if (!taskCountMap[t.due_date]) {
        taskCountMap[t.due_date] = 0;
      }
      taskCountMap[t.due_date] += 1;
    }
  });

  // 해당 월의 1일과 마지막 날짜
  const firstDay = new Date(year, month, 1);
  const startDay = firstDay.getDay(); // 0(일) ~ 6(토)
  const lastDate = new Date(year, month + 1, 0).getDate();

  // 앞쪽 공백 칸
  for (let i = 0; i < startDay; i++) {
    const empty = document.createElement("div");
    empty.className = "h-9";
    grid.appendChild(empty);
  }

  // 실제 날짜 칸
  for (let day = 1; day <= lastDate; day++) {
    const dateStr = `${year}-${String(month + 1).padStart(2, "0")}-${String(
      day
    ).padStart(2, "0")}`;
    const count = taskCountMap[dateStr] || 0;

    const btn = document.createElement("button");
    btn.type = "button";

    let className =
      "flex h-9 flex-col items-center justify-center rounded-lg border border-transparent px-1 py-1.5 text-[11px] text-slate-700 hover:border-slate-300 hover:bg-slate-50";

    const isToday =
      year === today.getFullYear() &&
      month === today.getMonth() &&
      day === today.getDate();

    if (isToday) {
      className += " ring-1 ring-indigo-500 text-indigo-600 font-semibold";
    }

    if (selectedDate === dateStr) {
      className += " bg-indigo-50 border-indigo-400";
    }

    btn.className = className;

    btn.innerHTML = `
      <span>${day}</span>
      ${
        count > 0
          ? `<span class="mt-0.5 inline-flex items-center justify-center rounded-full bg-indigo-50 px-1.5 py-0.5 text-[10px] text-indigo-600">${count}개</span>`
          : ""
      }
    `;

    btn.addEventListener("click", () => {
      // 같은 날짜를 한 번 더 누르면 전체 보기로 토글
      if (selectedDate === dateStr) {
        selectedDate = null;
      } else {
        selectedDate = dateStr;
      }
      renderTaskList();
      renderCalendar(ALL_TASKS);
    });

    grid.appendChild(btn);
  }
}

/**
 * 달력 월 변경
 */
function changeMonth(delta) {
  const today = new Date();

  if (currentYear === null || currentMonth === null) {
    currentYear = today.getFullYear();
    currentMonth = today.getMonth();
  }

  currentMonth += delta;

  if (currentMonth < 0) {
    currentMonth = 11;
    currentYear -= 1;
  } else if (currentMonth > 11) {
    currentMonth = 0;
    currentYear += 1;
  }

  renderCalendar(ALL_TASKS);
}

/**
 * 할 일 마감일(날짜) 변경 다이얼로그
 */
async function openChangeDateDialog(task) {
  const token = getToken();
  if (!token) {
    window.location.href = "/";
    return;
  }

  const current = task.due_date || "";
  const input = window.prompt(
    "마감일을 YYYY-MM-DD 형식으로 입력하세요.\n빈 값으로 두면 날짜를 제거합니다.",
    current
  );

  if (input === null) {
    // 사용자가 취소를 누른 경우
    return;
  }

  const trimmed = input.trim();

  const payload = {
    // 제목/내용은 기존 값 유지
    title: task.title,
    description: task.description || "",
    due_date: trimmed === "" ? null : trimmed,
  };

  try {
    const res = await fetch(`${API_BASE}/tasks/${task.id}`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      console.error("Task date update error:", await res.text());
      alert("마감일을 수정하는 중 오류가 발생했습니다.");
      return;
    }

    // 수정 완료 후 목록 새로고침
    await loadTasks({
      Authorization: `Bearer ${token}`,
    });
  } catch (err) {
    console.error("마감일 수정 중 예기치 못한 오류:", err);
    alert("마감일을 수정하는 중 예기치 못한 오류가 발생했습니다.");
  }
}

/**
 * 할 일 삭제
 */
async function handleDeleteTask(task) {
  const token = getToken();
  if (!token) {
    window.location.href = "/";
    return;
  }

  const ok = window.confirm(`'${task.title}' 할 일을 삭제할까요?`);
  if (!ok) return;

  try {
    const res = await fetch(`${API_BASE}/tasks/${task.id}`, {
      method: "DELETE",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!res.ok && res.status !== 204) {
      console.error("Task delete error:", await res.text());
      alert("할 일을 삭제하는 중 오류가 발생했습니다.");
      return;
    }

    // 삭제 후 목록 새로고침
    await loadTasks({
      Authorization: `Bearer ${token}`,
    });
  } catch (err) {
    console.error("할 일 삭제 중 예기치 못한 오류:", err);
    alert("할 일을 삭제하는 중 예기치 못한 오류가 발생했습니다.");
  }
}

/**
 * 단일 할 일 제목/내용 수정 다이얼로그
 */
async function openEditTaskDialog(task) {
  const token = getToken();
  if (!token) {
    window.location.href = "/";
    return;
  }

  const newTitle = window.prompt("할 일 제목을 수정하세요.", task.title || "");
  if (newTitle === null) {
    // 사용자가 취소를 눌렀을 때
    return;
  }

  const newDescription = window.prompt(
    "할 일 내용을 수정하세요.",
    task.description || ""
  );
  if (newDescription === null) {
    return;
  }

  const payload = {
    title: newTitle.trim(),
    description: newDescription.trim(),
  };

  try {
    const res = await fetch(`${API_BASE}/tasks/${task.id}`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      console.error("Task update error:", await res.text());
      alert("할 일을 수정하는 중 오류가 발생했습니다.");
      return;
    }

    // 수정 완료 후 목록 새로고침
    await loadTasks({
      Authorization: `Bearer ${token}`,
    });
  } catch (err) {
    console.error("할 일 수정 중 예기치 못한 오류:", err);
    alert("할 일을 수정하는 중 예기치 못한 오류가 발생했습니다.");
  }
}

/* ===========================
   새 할 일 추가 모달 관련
   =========================== */

function openTaskModal() {
  const backdrop = $("#task-modal-backdrop");
  const statusBox = $("#task-status");
  const titleInput = $("#task-title");
  const descInput = $("#task-description");
  const dueInput = $("#task-due-date");
  const categorySelect = $("#task-category");

  if (backdrop) {
    backdrop.classList.remove("hidden");
    backdrop.classList.add("flex");
  }

  // 필드 리셋
  if (titleInput) titleInput.value = "";
  if (descInput) descInput.value = "";
  if (categorySelect) categorySelect.value = "";

  // 선택된 날짜가 있으면 그걸 기본값으로, 없으면 오늘 날짜
  if (dueInput) {
    let baseDate = selectedDate;
    if (!baseDate) {
      const today = new Date();
      const y = today.getFullYear();
      const m = String(today.getMonth() + 1).padStart(2, "0");
      const d = String(today.getDate()).padStart(2, "0");
      baseDate = `${y}-${m}-${d}`;
    }
    dueInput.value = baseDate;
  }

  // 상태 메시지 초기화
  if (statusBox) {
    statusBox.className = "mt-1 hidden rounded-md px-3 py-2 text-[11px]";
    statusBox.textContent = "";
  }

  // 프로젝트 select 최신 상태로
  populateTaskProjectSelect();
}

function closeTaskModal() {
  const backdrop = $("#task-modal-backdrop");
  if (backdrop) {
    backdrop.classList.add("hidden");
    backdrop.classList.remove("flex");
  }
}

function showTaskStatus(message, type = "info") {
  const box = $("#task-status");
  if (!box) return;

  box.textContent = message;
  box.className =
    "mt-1 max-h-24 overflow-y-auto whitespace-pre-wrap break-words rounded-md px-3 py-2 text-[11px]";

  if (type === "error") {
    box.classList.add("bg-red-50", "text-red-700");
  } else if (type === "success") {
    box.classList.add("bg-emerald-50", "text-emerald-700");
  } else {
    box.classList.add("bg-slate-50", "text-slate-700");
  }
}

/**
 * 새 할 일 생성 처리
 */
async function handleTaskCreate(event) {
  event.preventDefault();

  const token = getToken();
  if (!token) {
    window.location.href = "/";
    return;
  }

  const titleInput = $("#task-title");
  const descInput = $("#task-description");
  const dueInput = $("#task-due-date");
  const categorySelect = $("#task-category");
  const projectSelect = $("#task-project-select");
  const submitBtn = $("#task-create-submit");

  const title = titleInput ? titleInput.value.trim() : "";
  if (!title) {
    showTaskStatus("제목을 입력해주세요.", "error");
    return;
  }

  const description = descInput ? descInput.value.trim() : "";
  const dueDateRaw = dueInput ? dueInput.value.trim() : "";
  const selectedCategory = categorySelect ? categorySelect.value : "";
  const projectId =
    projectSelect && projectSelect.value ? Number(projectSelect.value) : null;

  // 카테고리 매핑 (백엔드 Enum과 맞추기 위해)
  let category = null;
  if (selectedCategory) {
    if (
      selectedCategory === "work" ||
      selectedCategory === "personal" ||
      selectedCategory === "meeting" ||
      selectedCategory === "other"
    ) {
      category = selectedCategory;
    } else if (selectedCategory === "urgent") {
      category = "work";
    } else if (selectedCategory === "etc") {
      category = "other";
    }
  }

  const payload = {
    title,
    description,
    due_date: dueDateRaw || null,
    category,
    project_id: projectId,
  };

  try {
    if (submitBtn) {
      submitBtn.disabled = true;
      submitBtn.textContent = "저장 중...";
    }

    showTaskStatus("새 할 일을 생성 중입니다...", "info");

    const res = await fetch(`${API_BASE}/tasks/`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });

    const data = await res.json();

    if (!res.ok) {
      const msg =
        data?.detail || "할 일을 생성하는 중 오류가 발생했습니다.";
      showTaskStatus(msg, "error");
      return;
    }

    showTaskStatus("할 일이 생성되었습니다.", "success");

    // 목록 + 달력 새로고침
    await loadTasks({
      Authorization: `Bearer ${token}`,
    });

    // 잠깐 상태를 보여주고 모달 닫기
    setTimeout(() => {
      closeTaskModal();
    }, 400);
  } catch (err) {
    console.error("할 일 생성 중 오류:", err);
    showTaskStatus(
      "할 일을 생성하는 중 예기치 못한 오류가 발생했습니다.",
      "error"
    );
  } finally {
    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.textContent = "할 일 추가하기";
    }
  }
}

/* ===========================
   AI 회의록 업로드 모달 관련
   =========================== */

function openAiModal() {
  const backdrop = $("#ai-modal-backdrop");
  const statusBox = $("#ai-status");
  const resultPreview = $("#ai-result-preview");
  const resultList = $("#ai-result-tasks");
  const fileInput = $("#ai-file");
  const titleInput = $("#ai-title");

  if (backdrop) {
    backdrop.classList.remove("hidden");
    backdrop.classList.add("flex");
  }

  // 상태/결과 초기화
  if (statusBox) {
    statusBox.className = "mt-3 hidden rounded-md px-3 py-2 text-xs";
    statusBox.textContent = "";
  }

  if (resultPreview) {
    resultPreview.classList.add("hidden");
  }
  if (resultList) {
    resultList.innerHTML = "";
  }
  if (fileInput) {
    fileInput.value = "";
  }
  if (titleInput) {
    // 제목은 직전 값 유지하고 싶으면 주석 처리
    // titleInput.value = "";
  }

  // ✅ 모달 열릴 때에도 프로젝트 select 최신 상태로
  populateProjectSelect();
}

function closeAiModal() {
  const backdrop = $("#ai-modal-backdrop");
  if (backdrop) {
    backdrop.classList.add("hidden");
    backdrop.classList.remove("flex");
  }
}

function showAiStatus(message, type = "info") {
  const box = $("#ai-status");
  if (!box) return;

  // 긴 에러/응답도 박스 안에서 스크롤되도록 스타일 지정
  box.textContent = message;
  box.className =
    "mt-3 max-h-40 overflow-y-auto whitespace-pre-wrap break-words rounded-md px-3 py-2 text-xs";

  if (type === "error") {
    box.classList.add("bg-red-50", "text-red-700");
  } else if (type === "success") {
    box.classList.add("bg-emerald-50", "text-emerald-700");
  } else {
    box.classList.add("bg-slate-50", "text-slate-700");
  }
}

/**
 * ✅ 모달 안에서 새 프로젝트 생성
 */
async function handleCreateProjectFromModal() {
  const titleInput = $("#ai-new-project-title");
  if (!titleInput) return;

  const title = titleInput.value.trim();
  if (!title) {
    showAiStatus("프로젝트 이름을 입력해주세요.", "error");
    return;
  }

  const token = getToken();
  if (!token) {
    window.location.href = "/";
    return;
  }

  try {
    const res = await fetch(`${API_BASE}/projects/`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        title,
        color: "#4f46e5", // 기본 색상
      }),
    });

    const data = await res.json();

    if (!res.ok) {
      const msg =
        data?.detail || "프로젝트 생성 중 오류가 발생했습니다.";
      showAiStatus(msg, "error");
      return;
    }

    // 캐시에 추가하고 select 갱신 + 새 프로젝트 선택
    PROJECTS_CACHE.push(data);
    populateProjectSelect(data.id);
    titleInput.value = "";

    showAiStatus(`'${data.title}' 프로젝트가 생성되었습니다.`, "success");
  } catch (err) {
    console.error("프로젝트 생성 오류:", err);
    showAiStatus(
      "프로젝트 생성 중 예기치 못한 오류가 발생했습니다.",
      "error"
    );
  }
}

/**
 * ✅ 새 일정 추가 모달 안에서 새 프로젝트 생성
 */
async function handleCreateProjectFromTaskModal() {
  const titleInput = $("#task-new-project-title");
  if (!titleInput) return;

  const title = titleInput.value.trim();
  if (!title) {
    alert("프로젝트 이름을 입력해주세요.");
    return;
  }

  const token = getToken();
  if (!token) {
    window.location.href = "/";
    return;
  }

  try {
    const res = await fetch(`${API_BASE}/projects/`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        title,
        color: "#4f46e5", // 기본 색상
      }),
    });

    const data = await res.json();

    if (!res.ok) {
      console.error("새 프로젝트 생성 오류:", data);
      alert(data?.detail || "프로젝트 생성 중 오류가 발생했습니다.");
      return;
    }

    // ✅ 캐시에 추가
    PROJECTS_CACHE.push(data);

    // ✅ 두 모달의 select 박스 둘 다 갱신
    populateProjectSelect();
    populateTaskProjectSelect(data.id); // 새 프로젝트를 선택 상태로

    // 입력창 비우기
    titleInput.value = "";
    alert(`'${data.title}' 프로젝트가 생성되었습니다.`);
  } catch (err) {
    console.error("새 프로젝트 생성 중 예기치 못한 오류:", err);
    alert("프로젝트 생성 중 예기치 못한 오류가 발생했습니다.");
  }
}

/**
 * AI 업로드 폼 제출 처리
 */
async function handleAiUpload(event) {
  event.preventDefault();

  const token = getToken();
  if (!token) {
    window.location.href = "/";
    return;
  }

  const fileInput = $("#ai-file");
  const titleInput = $("#ai-title");
  const projectSelect = $("#ai-project-select");
  const submitBtn = $("#ai-upload-submit");
  const resultPreview = $("#ai-result-preview");
  const resultList = $("#ai-result-tasks");

  if (!fileInput || !fileInput.files || fileInput.files.length === 0) {
    showAiStatus("회의록 .txt 파일을 선택해주세요.", "error");
    return;
  }

  const file = fileInput.files[0];
  const title = titleInput ? titleInput.value.trim() : "";
  const projectId =
    projectSelect && projectSelect.value ? projectSelect.value : "";

  const formData = new FormData();
  formData.append("file", file);
  if (title) {
    formData.append("title", title);
  }
  if (projectId) {
    formData.append("project_id", projectId);
  }

  try {
    if (submitBtn) {
      submitBtn.disabled = true;
      submitBtn.textContent = "분석 중...";
    }
    showAiStatus("AI가 회의록을 분석 중입니다. 잠시만 기다려주세요...", "info");

    const res = await fetch(`${API_BASE}/meetings/analyze`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      body: formData,
    });

    const data = await res.json();

    if (!res.ok) {
      const msg =
        data?.detail || "AI 분석 중 오류가 발생했습니다. 다시 시도해주세요.";
      showAiStatus(msg, "error");
      return;
    }

    // ✅ 직전 분석 MeetingRecord ID 저장
    LAST_AI_MEETING_ID = data.meeting_id || null;

    // ai_result 안에 tasks 배열이 있다고 가정
    const tasks = data.ai_result?.tasks ?? [];

    showAiStatus(
      `AI 분석 완료! 총 ${tasks.length}개의 할 일이 추출되었습니다.`,
      "success"
    );

    if (resultPreview && resultList) {
      resultPreview.classList.remove("hidden");
      resultList.innerHTML = "";

      if (!tasks.length) {
        resultList.innerHTML =
          '<li class="text-slate-500">추출된 할 일이 없습니다.</li>';
      } else {
        tasks.slice(0, 10).forEach((t, idx) => {
          const li = document.createElement("li");
          li.className = "flex items-center justify-between gap-2";
          li.innerHTML = `
            <label class="flex items-center gap-2 min-w-0">
              <input
                type="checkbox"
                class="ai-task-checkbox h-3 w-3 rounded border-slate-300 text-emerald-600 focus:ring-emerald-500"
                data-index="${idx}"
                checked
              />
              <div class="min-w-0">
                <p class="truncate font-medium">${idx + 1}. ${t.title}</p>
                ${
                  t.due_date
                    ? `<p class="text-[11px] text-slate-500">마감일: ${t.due_date}</p>`
                    : ""
                }
              </div>
            </label>
          `;
          resultList.appendChild(li);
        });

        if (tasks.length > 10) {
          const moreLi = document.createElement("li");
          moreLi.className = "text-[11px] text-slate-400 mt-1";
          moreLi.textContent = `... 외 ${tasks.length - 10}개`;
          resultList.appendChild(moreLi);
        }
      }
    }
  } catch (err) {
    console.error("AI 업로드/분석 중 오류:", err);
    showAiStatus(
      "AI 분석 중 예기치 못한 오류가 발생했습니다. 잠시 후 다시 시도해주세요.",
      "error"
    );
  } finally {
    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.textContent = "AI로 분석하기";
    }
  }
}

/**
 * ✅ AI 결과에서 선택된 항목만 실제 Tasks로 생성
 */
async function handleAddSelectedTasks() {
  const token = getToken();
  if (!token) {
    window.location.href = "/";
    return;
  }

  if (!LAST_AI_MEETING_ID) {
    showAiStatus("먼저 AI 분석을 실행한 후 사용할 수 있습니다.", "error");
    return;
  }

  const checkboxes = document.querySelectorAll(".ai-task-checkbox");
  const selectedIndexes = [];

  checkboxes.forEach((cb) => {
    if (cb.checked) {
      const idx = parseInt(cb.dataset.index || "0", 10);
      if (!Number.isNaN(idx)) {
        selectedIndexes.push(idx);
      }
    }
  });

  if (!selectedIndexes.length) {
    showAiStatus("추가할 할 일을 하나 이상 선택해주세요.", "error");
    return;
  }

  try {
    showAiStatus("선택한 할 일을 생성 중입니다...", "info");

    const res = await fetch(
      `${API_BASE}/meetings/${LAST_AI_MEETING_ID}/create_tasks`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          selected_indexes: selectedIndexes,
        }),
      }
    );

    const data = await res.json();

    if (!res.ok) {
      const msg =
        data?.detail ||
        "선택한 할 일을 생성하는 중 오류가 발생했습니다.";
      showAiStatus(msg, "error");
      return;
    }

    const createdCount = data.created_count ?? 0;
    showAiStatus(
      `선택한 할 일 ${createdCount}개가 생성되었습니다.`,
      "success"
    );

    // ✅ 대시보드 할 일 목록 새로고침
    const tokenHeaders = {
      Authorization: `Bearer ${token}`,
    };
    await loadTasks(tokenHeaders);
  } catch (err) {
    console.error("선택한 할 일 생성 오류:", err);
    showAiStatus(
      "선택한 할 일을 생성하는 중 예기치 못한 오류가 발생했습니다.",
      "error"
    );
  }
}

/* ===========================
   마이페이지 관련 함수들
   =========================== */

function showSection(section) {
  const dashboard = $("#dashboard-section");
  const mypage = $("#mypage-section");
  const tabList = $("#nav-tab-list");
  const tabMy = $("#nav-tab-mypage");

  if (section === "mypage") {
    if (dashboard) dashboard.classList.add("hidden");
    if (mypage) mypage.classList.remove("hidden");

    if (tabList)
      tabList.className =
        "flex flex-col items-center text-slate-500";
    if (tabMy)
      tabMy.className =
        "flex flex-col items-center text-indigo-600";
  } else {
    // 기본: 대시보드
    if (dashboard) dashboard.classList.remove("hidden");
    if (mypage) mypage.classList.add("hidden");

    if (tabList)
      tabList.className =
        "flex flex-col items-center text-indigo-600";
    if (tabMy)
      tabMy.className =
        "flex flex-col items-center text-slate-500";
  }
}

function setMypageStatus(message, type = "info") {
  const box = $("#mypage-status");
  if (!box) return;

  if (!message) {
    box.className = "mt-2 hidden rounded-md px-3 py-2 text-[11px]";
    box.textContent = "";
    return;
  }

  box.textContent = message;
  box.className =
    "mt-2 max-h-24 overflow-y-auto whitespace-pre-wrap break-words rounded-md px-3 py-2 text-[11px]";

  if (type === "error") {
    box.classList.add("bg-red-50", "text-red-700");
  } else if (type === "success") {
    box.classList.add("bg-emerald-50", "text-emerald-700");
  } else {
    box.classList.add("bg-slate-50", "text-slate-700");
  }
}

function renderSubscriptionList(subscriptions) {
  const listEl = $("#mypage-subscription-list");
  if (!listEl) return;

  listEl.innerHTML = "";

  if (!subscriptions || !subscriptions.length) {
    listEl.innerHTML =
      '<p class="text-xs text-slate-500">아직 구독 중인 공유 일정이 없습니다.</p>';
    return;
  }

  subscriptions.forEach((sub) => {
    const li = document.createElement("div");
    li.className =
      "flex items-center justify-between rounded-md border border-slate-100 px-3 py-2 mb-2";

    const target = sub.target_user || {};
    const name = target.name || "이름 없음";
    const email = target.email || "";
    const code = target.share_code || "";

    li.innerHTML = `
      <div class="min-w-0">
        <p class="truncate text-xs font-medium text-slate-800">${name}</p>
        <p class="truncate text-[11px] text-slate-500">${email}</p>
        ${code ? `<p class="text-[11px] text-slate-400">공유 코드: ${code}</p>` : ""}
      </div>
      <button
        type="button"
        class="mypage-sub-delete-btn rounded-md border border-red-200 px-2 py-0.5 text-[11px] text-red-600 hover:bg-red-50 shrink-0"
        data-id="${sub.id}"
      >
        삭제
      </button>
    `;

    const delBtn = li.querySelector(".mypage-sub-delete-btn");
    if (delBtn) {
      delBtn.addEventListener("click", () => {
        const id = Number(delBtn.dataset.id || "0");
        if (!Number.isNaN(id)) {
          handleDeleteSubscription(id);
        }
      });
    }

    listEl.appendChild(li);
  });
}

async function loadMyPage() {
  const token = getToken();
  if (!token) {
    window.location.href = "/";
    return;
  }

  const headers = {
    Authorization: `Bearer ${token}`,
  };

  const nameInput = $("#mypage-name-input");
  const emailEl = $("#mypage-user-email");
  const shareEl = $("#mypage-share-code");
  const shareInlineEl = $("#mypage-share-code-inline");

  try {
    setMypageStatus("내 정보를 불러오는 중입니다...", "info");

    // 1) 내 프로필 정보
    const meRes = await fetch(`${API_BASE}/users/me`, { headers });
    if (handleAuthError(meRes.status)) return;

    if (meRes.ok) {
      const me = await meRes.json();
      if (nameInput && me.name) nameInput.value = me.name;
      if (emailEl) emailEl.textContent = me.email || "";
      if (shareEl) shareEl.textContent = me.share_code || "-";
      if (shareInlineEl) shareInlineEl.textContent = me.share_code || "-";
    }

    // 2) 구독 목록
    const subRes = await fetch(`${API_BASE}/users/me/subscriptions`, {
      headers,
    });
    if (handleAuthError(subRes.status)) return;

    if (subRes.ok) {
      const subs = await subRes.json();
      SUBSCRIPTIONS_CACHE = subs || [];
      renderSubscriptionList(SUBSCRIPTIONS_CACHE);
    }

    setMypageStatus("마이페이지 정보를 불러왔습니다.", "success");
    setTimeout(() => setMypageStatus("", "info"), 1200);
  } catch (err) {
    console.error("마이페이지 로딩 중 오류:", err);
    setMypageStatus(
      "마이페이지 정보를 불러오는 중 오류가 발생했습니다.",
      "error"
    );
  }
}

async function handleSaveProfile() {
  const token = getToken();
  if (!token) {
    window.location.href = "/";
    return;
  }

  const nameInput = $("#mypage-name-input");
  const name = nameInput ? nameInput.value.trim() : "";

  try {
    setMypageStatus("내 정보를 저장하는 중입니다...", "info");

    const res = await fetch(`${API_BASE}/users/me`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ name }),
    });

    const data = await res.json();

    if (!res.ok) {
      const msg = data?.detail || "정보 저장 중 오류가 발생했습니다.";
      setMypageStatus(msg, "error");
      return;
    }

    setMypageStatus("내 정보가 저장되었습니다.", "success");
    setTimeout(() => setMypageStatus("", "info"), 1200);
  } catch (err) {
    console.error("프로필 저장 오류:", err);
    setMypageStatus("정보 저장 중 예기치 못한 오류가 발생했습니다.", "error");
  }
}

async function handleAddSubscription() {
  const token = getToken();
  if (!token) {
    window.location.href = "/";
    return;
  }

  const input = $("#mypage-share-input");
  const code = input ? input.value.trim() : "";

  if (!code) {
    setMypageStatus("추가할 친구의 공유 코드를 입력해주세요.", "error");
    return;
  }

  try {
    setMypageStatus("공유 일정을 추가하는 중입니다...", "info");

    const res = await fetch(`${API_BASE}/users/me/subscriptions`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ share_code: code }),
    });

    const data = await res.json();

    if (!res.ok) {
      const msg = data?.detail || "공유 추가 중 오류가 발생했습니다.";
      setMypageStatus(msg, "error");
      return;
    }

    // 새 구독을 캐시에 추가하고 목록 갱신
    SUBSCRIPTIONS_CACHE.push(data);
    renderSubscriptionList(SUBSCRIPTIONS_CACHE);

    if (input) input.value = "";

    setMypageStatus("공유 일정이 추가되었습니다.", "success");
    setTimeout(() => setMypageStatus("", "info"), 1200);
  } catch (err) {
    console.error("공유 추가 오류:", err);
    setMypageStatus(
      "공유 일정을 추가하는 중 예기치 못한 오류가 발생했습니다.",
      "error"
    );
  }
}

async function handleDeleteSubscription(id) {
  const token = getToken();
  if (!token) {
    window.location.href = "/";
    return;
  }

  const ok = window.confirm("이 공유 일정을 구독 해제할까요?");
  if (!ok) return;

  try {
    const res = await fetch(`${API_BASE}/users/me/subscriptions/${id}`, {
      method: "DELETE",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!res.ok && res.status !== 204) {
      console.error("구독 삭제 오류:", await res.text());
      setMypageStatus("공유 일정을 삭제하는 중 오류가 발생했습니다.", "error");
      return;
    }

    SUBSCRIPTIONS_CACHE = SUBSCRIPTIONS_CACHE.filter((s) => s.id !== id);
    renderSubscriptionList(SUBSCRIPTIONS_CACHE);

    setMypageStatus("공유 일정 구독이 해제되었습니다.", "success");
    setTimeout(() => setMypageStatus("", "info"), 1200);
  } catch (err) {
    console.error("구독 삭제 중 예기치 못한 오류:", err);
    setMypageStatus(
      "공유 일정을 삭제하는 중 예기치 못한 오류가 발생했습니다.",
      "error"
    );
  }
}

/**
 * 초기 진입 처리
 */
window.addEventListener("DOMContentLoaded", () => {
  // 1) 해시에 토큰이 있으면(localStorage로 이동)
  consumeTokenFromHash();

  // 2) 토큰 없으면 로그인 페이지로
  if (!getToken()) {
    window.location.href = "/";
    return;
  }

  // 달력 이전/다음 월 버튼
  const calPrevBtn = $("#calendar-prev");
  if (calPrevBtn) {
    calPrevBtn.addEventListener("click", () => {
      changeMonth(-1);
    });
  }

  const calNextBtn = $("#calendar-next");
  if (calNextBtn) {
    calNextBtn.addEventListener("click", () => {
      changeMonth(1);
    });
  }

  // 달력 필터 리셋 (전체 보기)
  const calResetBtn = $("#calendar-reset-filter");
  if (calResetBtn) {
    calResetBtn.addEventListener("click", () => {
      selectedDate = null;
      renderTaskList();
      renderCalendar(ALL_TASKS);
    });
  }

  // 로그아웃
  const logoutBtn = $("#logout-btn");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", () => {
      setToken(null);
      window.location.href = "/";
    });
  }

  // 새로고침 버튼
  const refreshBtn = $("#btn-refresh-dashboard");
  if (refreshBtn) {
    refreshBtn.addEventListener("click", () => {
      loadDashboard();
    });
  }

  // ✅ 새 할 일 모달 열기 버튼 (+)
  const openTaskBtn = $("#btn-open-task-modal");
  if (openTaskBtn) {
    openTaskBtn.addEventListener("click", () => {
      openTaskModal();
    });
  }

  // 새 할 일 모달 닫기 (X 버튼)
  const taskCloseBtn = $("#task-modal-close");
  if (taskCloseBtn) {
    taskCloseBtn.addEventListener("click", () => {
      closeTaskModal();
    });
  }

  // 새 할 일 모달 닫기 (취소 버튼)
  const taskCancelBtn = $("#task-cancel-btn");
  if (taskCancelBtn) {
    taskCancelBtn.addEventListener("click", () => {
      closeTaskModal();
    });
  }

  // 모달 바깥 클릭 시 닫기
  const taskBackdrop = $("#task-modal-backdrop");
  if (taskBackdrop) {
    taskBackdrop.addEventListener("click", (e) => {
      if (e.target === taskBackdrop) {
        closeTaskModal();
      }
    });
  }

  // 새 할 일 생성 폼 submit
  const taskForm = $("#task-create-form");
  if (taskForm) {
    taskForm.addEventListener("submit", handleTaskCreate);
  }

  // ✅ AI 모달 버튼
  const openAiBtn = $("#btn-open-ai-modal");
  if (openAiBtn) {
    openAiBtn.addEventListener("click", () => {
      openAiModal();
    });
  }

  const aiCloseBtn = $("#ai-modal-close");
  if (aiCloseBtn) {
    aiCloseBtn.addEventListener("click", () => {
      closeAiModal();
    });
  }

  const aiBackdrop = $("#ai-modal-backdrop");
  if (aiBackdrop) {
    aiBackdrop.addEventListener("click", (e) => {
      // 바깥 영역 클릭 시 모달 닫기 (카드 내부 클릭은 무시)
      if (e.target === aiBackdrop) {
        closeAiModal();
      }
    });
  }

  const aiForm = $("#ai-upload-form");
  if (aiForm) {
    aiForm.addEventListener("submit", handleAiUpload);
  }

  // ✅ 새 프로젝트 생성 버튼
  const createProjectBtn = $("#ai-create-project-btn");
  if (createProjectBtn) {
    createProjectBtn.addEventListener("click", handleCreateProjectFromModal);
  }

  // ✅ 선택한 할 일 추가하기 버튼
  const addSelectedTasksBtn = $("#ai-add-selected-tasks-btn");
  if (addSelectedTasksBtn) {
    addSelectedTasksBtn.addEventListener("click", handleAddSelectedTasks);
  }

  // ✅ 새 일정 모달 - 새 프로젝트 추가 버튼
  const taskCreateProjectBtn = $("#task-create-project-btn");
  if (taskCreateProjectBtn) {
    taskCreateProjectBtn.addEventListener("click", (e) => {
      e.preventDefault();
      handleCreateProjectFromTaskModal();
    });
  }

  // 하단 탭: 목록 / 마이페이지 전환
  const tabList = $("#nav-tab-list");
  if (tabList) {
    tabList.addEventListener("click", () => {
      showSection("dashboard");
    });
  }

  const tabMy = $("#nav-tab-mypage");
  if (tabMy) {
    tabMy.addEventListener("click", () => {
      showSection("mypage");
      loadMyPage();
    });
  }

  // 마이페이지 - 내 정보 저장 버튼
  const mypageSaveBtn = $("#mypage-save-btn");
  if (mypageSaveBtn) {
    mypageSaveBtn.addEventListener("click", (e) => {
      e.preventDefault();
      handleSaveProfile();
    });
  }

  // 마이페이지 - 친구 공유 코드 추가 버튼
  const mypageShareAddBtn = $("#mypage-share-add-btn");
  if (mypageShareAddBtn) {
    mypageShareAddBtn.addEventListener("click", (e) => {
      e.preventDefault();
      handleAddSubscription();
    });
  }

  // 초기에는 대시보드 섹션 보이기
  showSection("dashboard");

  // 초기 대시보드 로딩
  loadDashboard();
});