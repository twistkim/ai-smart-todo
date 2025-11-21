// static/js/auth.js

const API_BASE = ""; // 같은 도메인에서 제공되므로 prefix 없음

function $(selector) {
  return document.querySelector(selector);
}

function showMessage(message, type = "info") {
  const box = $("#auth-message");
  if (!box) return;

  box.textContent = message;
  box.classList.remove(
    "hidden",
    "bg-red-50",
    "text-red-700",
    "bg-emerald-50",
    "text-emerald-700",
    "bg-slate-50",
    "text-slate-700"
  );

  if (type === "error") {
    box.classList.add("bg-red-50", "text-red-700");
  } else if (type === "success") {
    box.classList.add("bg-emerald-50", "text-emerald-700");
  } else {
    box.classList.add("bg-slate-50", "text-slate-700");
  }
}

function clearMessage() {
  const box = $("#auth-message");
  if (!box) return;
  box.classList.add("hidden");
  box.textContent = "";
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

// 탭 전환
function switchToLogin() {
  const loginForm = $("#login-form");
  const registerForm = $("#register-form");

  if (loginForm) loginForm.classList.remove("hidden");
  if (registerForm) registerForm.classList.add("hidden");

  const tabLogin = $("#tab-login");
  const tabRegister = $("#tab-register");

  if (tabLogin) {
    tabLogin.classList.add("border-indigo-500", "text-indigo-600");
    tabLogin.classList.remove("text-slate-500");
  }
  if (tabRegister) {
    tabRegister.classList.remove("border-indigo-500", "text-indigo-600");
    tabRegister.classList.add("text-slate-500");
  }
}

function switchToRegister() {
  const loginForm = $("#login-form");
  const registerForm = $("#register-form");

  if (loginForm) loginForm.classList.add("hidden");
  if (registerForm) registerForm.classList.remove("hidden");

  const tabLogin = $("#tab-login");
  const tabRegister = $("#tab-register");

  if (tabRegister) {
    tabRegister.classList.add("border-indigo-500", "text-indigo-600");
    tabRegister.classList.remove("text-slate-500");
  }
  if (tabLogin) {
    tabLogin.classList.remove("border-indigo-500", "text-indigo-600");
    tabLogin.classList.add("text-slate-500");
  }
}

// 회원가입 처리
async function handleRegister(event) {
  event.preventDefault();
  clearMessage();

  const name = $("#register-name")?.value.trim();
  const email = $("#register-email")?.value.trim();
  const password = $("#register-password")?.value;

  if (!name || !email || !password) {
    showMessage("이름, 이메일, 비밀번호를 모두 입력해주세요.", "error");
    return;
  }

  try {
    const res = await fetch(`${API_BASE}/auth/register`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ name, email, password }),
    });

    const data = await res.json();

    if (!res.ok) {
      const msg = data?.detail || "회원가입에 실패했습니다.";
      showMessage(msg, "error");
      return;
    }

    // 토큰 저장
    if (data.access_token) {
      setToken(data.access_token);
    }

    // 메인 대시보드로 이동
    window.location.href = "/index";
  } catch (err) {
    console.error(err);
    showMessage("서버와 통신 중 오류가 발생했습니다.", "error");
  }
}

// 로그인 처리
async function handleLogin(event) {
  event.preventDefault();
  clearMessage();

  const email = $("#login-email")?.value.trim();
  const password = $("#login-password")?.value;

  if (!email || !password) {
    showMessage("이메일과 비밀번호를 입력해주세요.", "error");
    return;
  }

  try {
    // OAuth2PasswordRequestForm 규격에 맞춰 username/password 로 전송
    const body = new URLSearchParams();
    body.append("username", email);
    body.append("password", password);

    const res = await fetch(`${API_BASE}/auth/login`, {
      method: "POST",
      headers: {
        "Content-Type": "application/x-www-form-urlencoded",
      },
      body,
    });

    const data = await res.json();

    if (!res.ok) {
      const msg = data?.detail || "로그인에 실패했습니다.";
      showMessage(msg, "error");
      return;
    }

    if (data.access_token) {
      setToken(data.access_token);
    }

    // 메인 대시보드로 이동
    window.location.href = "/index";
  } catch (err) {
    console.error(err);
    showMessage("서버와 통신 중 오류가 발생했습니다.", "error");
  }
}

// 초기 이벤트 바인딩
window.addEventListener("DOMContentLoaded", () => {
  const tabLogin = $("#tab-login");
  const tabRegister = $("#tab-register");
  const loginForm = $("#login-form");
  const registerForm = $("#register-form");

  if (tabLogin) {
    tabLogin.addEventListener("click", (e) => {
      e.preventDefault();
      clearMessage();
      switchToLogin();
    });
  }

  if (tabRegister) {
    tabRegister.addEventListener("click", (e) => {
      e.preventDefault();
      clearMessage();
      switchToRegister();
    });
  }

  if (loginForm) {
    loginForm.addEventListener("submit", handleLogin);
  }

  if (registerForm) {
    registerForm.addEventListener("submit", handleRegister);
  }

  // 이미 토큰이 있으면 바로 대시보드로 이동
  if (getToken()) {
    window.location.href = "/index";
  } else {
    switchToLogin();
  }
});