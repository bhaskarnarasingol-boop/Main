const apiBase = 'http://127.0.0.1:5001/api';

const loginBtn = document.getElementById('login-btn');
const registerBtn = document.getElementById('register-btn');
const logoutBtn = document.getElementById('logout-btn');
const dashboardBox = document.getElementById('dashboard-box');
const loginBox = document.getElementById('login-box');
const dashboardTitle = document.getElementById('dashboard-title');
const dashboardContent = document.getElementById('dashboard-content');

let currentToken = localStorage.getItem('authToken');
let currentRole = localStorage.getItem('authRole');
let quizTimerInterval = null;

async function request(url, options = {}) {
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {})
  };
  if (currentToken) {
    headers['Authorization'] = `Bearer ${currentToken}`;
  }
  const res = await fetch(url, {
    ...options,
    headers
  });
  return res.json();
}

async function showDashboard() {
  if (currentRole === 'user') {
    try {
      const result = await request(`${apiBase}/result`);
      if (result.error) {
        throw new Error(result.error);
      }
      const latest = result.latest_result || result;
      const history = result.history || (latest ? [latest] : []);

      loginBox.classList.add('hidden');
      dashboardBox.classList.remove('hidden');
      dashboardTitle.textContent = 'User Dashboard';
      dashboardContent.innerHTML = `
        <p>Your latest quiz score: <strong>${latest.score}/${latest.total}</strong></p>
        <p>Last attempt: ${new Date(latest.taken_at).toLocaleString()}</p>
        <h3>Recent attempts</h3>
        <ul>
          ${history.map((item, index) => `
            <li>Attempt ${history.length - index}: <strong>${item.score}/${item.total}</strong> on ${new Date(item.taken_at).toLocaleString()}</li>
          `).join('')}
        </ul>
        <button class="button" id="start-quiz-btn">Start Quiz</button>
      `;
      document.getElementById('start-quiz-btn').addEventListener('click', loadQuiz);
    } catch (err) {
      loginBox.classList.remove('hidden');
      dashboardBox.classList.add('hidden');
    }
  } else if (currentRole === 'admin') {
    try {
      const adminResult = await request(`${apiBase}/admin/dashboard`);
      if (adminResult.error) {
        throw new Error(adminResult.error);
      }
      loginBox.classList.add('hidden');
      dashboardBox.classList.remove('hidden');
      dashboardTitle.textContent = 'Admin Dashboard';
      dashboardContent.innerHTML = `
        <p>Total questions: ${adminResult.question_count}</p>
        <p>Registered users: ${adminResult.user_count}</p>
        <p>Current quiz time: <strong>${adminResult.quiz_time_minutes} minutes</strong></p>
        <form id="timer-form">
          <label for="timer-minutes">Set quiz time (minutes)</label>
          <input type="number" id="timer-minutes" min="1" max="60" value="${adminResult.quiz_time_minutes}" required>
          <button type="submit" class="button">Set a Time</button>
        </form>
        <h3>Latest Results</h3>
        <ul>${adminResult.latest_results.map(r => `<li>${r.username}: ${r.score}/${r.total} on ${new Date(r.taken_at).toLocaleString()}</li>`).join('')}</ul>
      `;
      document.getElementById('timer-form').addEventListener('submit', async (event) => {
        event.preventDefault();
        const minutes = document.getElementById('timer-minutes').value;
        const result = await request(`${apiBase}/admin/timer`, {
          method: 'PUT',
          body: JSON.stringify({ minutes: Number(minutes) })
        });
        if (result.error) {
          alert(result.error);
          return;
        }
        alert(`Quiz time set to ${result.quiz_time_minutes} minutes.`);
        await showDashboard();
      });
      return;
    } catch (err) {
      loginBox.classList.remove('hidden');
      dashboardBox.classList.add('hidden');
    }
  } else {
    loginBox.classList.remove('hidden');
    dashboardBox.classList.add('hidden');
  }
}

async function submitQuizForm(form, autoSubmitted = false) {
  const formData = new FormData(form);
  const answers = {};
  for (const [key, value] of formData.entries()) {
    answers[key.replace('question_', '')] = value;
  }

  const result = await request(`${apiBase}/submit`, {
    method: 'POST',
    body: JSON.stringify({ answers })
  });
  if (result.error) {
    alert(result.error);
    return;
  }

  dashboardTitle.textContent = 'Quiz Result';
  dashboardContent.innerHTML = `
    <p>Your score: <strong>${result.score}/${result.total}</strong></p>
    ${autoSubmitted ? '<p><strong>Time is up. Your quiz was submitted automatically.</strong></p>' : ''}
    <div>${result.answers.map(item => `
      <div class="answer-row">
        <p>${item.question}</p>
        <p>Selected: ${item.selected}</p>
        <p>Correct: ${item.correct}</p>
      </div>
    `).join('')}</div>
    <button class="button" id="back-home-btn">Back to Dashboard</button>
  `;
  document.getElementById('back-home-btn').addEventListener('click', showDashboard);
}

async function loadQuiz() {
  const data = await request(`${apiBase}/questions`);
  if (data.error) {
    alert(data.error);
    return;
  }

  const timerData = await request(`${apiBase}/timer`);
  const quizMinutes = timerData.quiz_time_minutes || 10;

  if (quizTimerInterval) {
    clearInterval(quizTimerInterval);
  }

  dashboardTitle.textContent = 'Quiz';
  dashboardContent.innerHTML = `
    <p id="quiz-timer">Time limit: ${quizMinutes} minute${quizMinutes > 1 ? 's' : ''}</p>
    <form id="quiz-form">
      ${data.map((question, index) => `
        <div class="question-block">
          <p><strong>${index + 1}. ${question.text}</strong></p>
          ${question.options.map(option => `
            <label class="option">
              <input type="radio" name="question_${question.id}" value="${option}" required>
              ${option}
            </label>
          `).join('')}
        </div>
      `).join('')}
      <div class="quiz-actions">
        <button type="button" id="verify-answers-btn" class="button">Verify Answers</button>
        <button type="submit" class="button">Submit Quiz</button>
      </div>
    </form>
  `;

  document.getElementById('quiz-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    await submitQuizForm(event.target, false);
  });

  document.getElementById('verify-answers-btn').addEventListener('click', async () => {
    const form = document.getElementById('quiz-form');
    const formData = new FormData(form);
    const answers = {};
    for (const [key, value] of formData.entries()) {
      answers[key.replace('question_', '')] = value;
    }

    const result = await request(`${apiBase}/verify`, {
      method: 'POST',
      body: JSON.stringify({ answers })
    });
    if (result.error) {
      alert(result.error);
      return;
    }

    result.answers.forEach(item => {
      const qName = `question_${item.id}`;
      const inputs = document.getElementsByName(qName);
      for (const input of inputs) {
        const label = input.closest('label');
        if (!label) continue;
        label.classList.remove('correct', 'wrong');
        if (input.value === item.selected) {
          label.classList.add(item.is_correct ? 'correct' : 'wrong');
        }
        if (!item.is_correct && input.value === item.correct) {
          label.classList.add('correct');
        }
      }
    });
  });

  if (quizMinutes > 0) {
    const deadline = Date.now() + (quizMinutes * 60 * 1000);
    const timerEl = document.getElementById('quiz-timer');
    quizTimerInterval = setInterval(async () => {
      const remaining = deadline - Date.now();
      if (remaining <= 0) {
        clearInterval(quizTimerInterval);
        quizTimerInterval = null;
        timerEl.textContent = 'Time is up!';
        const form = document.getElementById('quiz-form');
        if (form) {
          await submitQuizForm(form, true);
        }
        return;
      }
      const minutes = Math.floor(remaining / 60000);
      const seconds = Math.floor((remaining % 60000) / 1000);
      timerEl.textContent = `Time left: ${minutes}:${seconds.toString().padStart(2, '0')}`;
    }, 1000);
  }
}

loginBtn.addEventListener('click', async () => {
  const username = document.getElementById('username').value.trim();
  const password = document.getElementById('password').value.trim();
  const role = document.querySelector('input[name="role"]:checked').value;
  const result = await request(`${apiBase}/login`, {
    method: 'POST',
    body: JSON.stringify({ username, password, role })
  });
  if (result.error) {
    alert(result.error);
    return;
  }
  currentToken = result.token;
  currentRole = result.role;
  localStorage.setItem('authToken', currentToken);
  localStorage.setItem('authRole', currentRole);
  await showDashboard();
});

registerBtn.addEventListener('click', async () => {
  const username = document.getElementById('username').value.trim();
  const password = document.getElementById('password').value.trim();
  const result = await request(`${apiBase}/register`, {
    method: 'POST',
    body: JSON.stringify({ username, password })
  });
  if (result.error) {
    alert(result.error);
    return;
  }
  alert(result.message);
});

logoutBtn.addEventListener('click', async () => {
  await request(`${apiBase}/logout`, { method: 'POST' });
  currentToken = null;
  currentRole = null;
  localStorage.removeItem('authToken');
  localStorage.removeItem('authRole');
  loginBox.classList.remove('hidden');
  dashboardBox.classList.add('hidden');
});

if (currentToken && currentRole) {
  showDashboard();
}
