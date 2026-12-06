document.addEventListener("submit", (event) => {
  const form = event.target;
  const button = event.submitter;
  const prompt = button?.dataset.confirm || form.dataset.confirm;
  if (prompt && !window.confirm(prompt)) {
    event.preventDefault();
    return;
  }
  if (button?.dataset.busyText) {
    button.dataset.originalText = button.textContent;
    button.textContent = button.dataset.busyText;
    button.disabled = true;
  }
});

window.addEventListener("pageshow", () => {
  for (const button of document.querySelectorAll("[data-original-text]")) {
    button.textContent = button.dataset.originalText;
    button.disabled = false;
    delete button.dataset.originalText;
  }
});

for (const button of document.querySelectorAll("[data-demo-user]")) {
  button.addEventListener("click", () => {
    const username = document.querySelector("input[name=username]");
    const password = document.querySelector("input[name=password]");
    username.value = button.dataset.demoUser;
    password.value = "BookDemo2026!";
    username.focus();
  });
}

const search = document.querySelector("[data-search]");
if (search) {
  const input = search.querySelector("input[name=q]");
  const hints = {
    semantic: "例如：想看人工智能与未来社会的科幻小说",
    keyword: "输入书名、作者或图书编号",
  };
  for (const mode of search.querySelectorAll("input[name=mode]")) {
    mode.addEventListener("change", () => { input.placeholder = hints[mode.value]; });
  }
}

const stock = document.querySelector("[data-stock-preview]");
if (stock) {
  const select = document.querySelector("select[name=book_id]");
  select.addEventListener("change", () => {
    const option = select.selectedOptions[0];
    stock.hidden = !option?.value;
    stock.textContent = option?.value
      ? `当前可借 ${option.dataset.stock} 册，馆藏 ${option.dataset.total} 册。`
      : "";
  });
}
