(() => {
  "use strict";

  const boot = JSON.parse(document.getElementById("dugao-bootstrap").textContent);
  const projectId = boot.project.id;
  let rev = Number(boot.rev || 0);
  let dirty = false;
  let saving = false;
  let queued = false;
  let timer = null;

  const style = document.createElement("style");
  style.textContent = `
    [data-a="go:prompts"], [data-a="go:settings"], #file-pack,
    .sn-header .dugao-server-pill { display: none !important; }
    .dugao-net { position: fixed; right: 16px; bottom: 14px; z-index: 120;
      font: 12px/1.4 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;
      color: #6E6E73; background: rgba(255,255,255,.88); border: 1px solid rgba(60,60,67,.12);
      padding: 6px 10px; border-radius: 999px; box-shadow: 0 2px 10px rgba(0,0,0,.06); }
    .dugao-net.err { color: #B42318; background: #FFF1F0; border-color: #FDA29B; }
  `;
  document.head.appendChild(style);

  const status = document.createElement("div");
  status.className = "dugao-net";
  status.textContent = "连接服务端…";
  document.body.appendChild(status);

  function setStatus(text, isError = false) {
    status.textContent = text;
    status.classList.toggle("err", isError);
  }

  async function api(path, options = {}) {
    const headers = Object.assign(
      { "Content-Type": "application/json", "X-CSRF-Token": boot.csrf },
      options.headers || {}
    );
    const response = await fetch(path, {
      credentials: "same-origin",
      ...options,
      headers,
    });
    if (response.status === 401) {
      location.href = "/login";
      throw new Error("未登录");
    }
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || `请求失败（${response.status}）`);
    return data;
  }

  function currentPayload() {
    if (!window.p || !window.root || !window.project) return null;
    return {
      rev,
      state: {
        p: window.p,
        books: window.root.books || [],
        jobs: window.project.jobs || [],
      },
    };
  }

  async function flush(immediate = false) {
    if (timer) {
      clearTimeout(timer);
      timer = null;
    }
    const payload = currentPayload();
    if (!payload || (!dirty && !immediate)) return;
    if (saving) {
      queued = true;
      return;
    }
    saving = true;
    setStatus("保存中…");
    try {
      const result = await api(`/api/projects/${projectId}/workbench`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      rev = result.rev;
      dirty = false;
      setStatus("已保存到服务器");
      const saved = document.querySelector(".saved");
      if (saved) saved.textContent = "已保存到服务器";
    } catch (error) {
      setStatus(error.message || "保存失败", true);
      if (String(error.message).includes("新版本")) {
        alert(error.message + "\n请先复制当前文字，再刷新页面。");
      }
    } finally {
      saving = false;
      if (queued) {
        queued = false;
        setTimeout(() => flush(), 300);
      }
    }
  }

  function scheduleSave() {
    dirty = true;
    setStatus("待保存…");
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => flush(), 900);
  }

  function installHooks() {
    if (window.__dugaoBridgeInstalled) return;
    window.__dugaoBridgeInstalled = true;

    window.save = scheduleSave;

    window.exportPromptPack = function () {
      window.tip?.("正式提示词仅能在管理员后台维护");
    };

    window.run = async function (key) {
      window.tip?.("该节点尚未接入已确认的服务端提示词；请先手动编辑保存，当前不会生成模拟稿件。");
      setStatus("节点未配置：" + key, true);
    };

    document.addEventListener("click", (event) => {
      const trigger = event.target.closest("[data-a]");
      if (!trigger) return;
      const action = trigger.dataset.a || "";
      if (action === "exportPack" || action === "importPack" || action.startsWith("go:prompts")) {
        event.preventDefault();
        event.stopImmediatePropagation();
        window.tip?.("提示词与配置包入口已关闭");
      }
      if (action === "projects") {
        event.preventDefault();
        location.href = "/";
      }
      if (action === "checkpoint") {
        setTimeout(async () => {
          await flush(true);
          try {
            await api(`/api/projects/${projectId}/checkpoints`, {
              method: "POST",
              body: JSON.stringify({ rev, state: currentPayload()?.state, label: "V6 手动快照" }),
            });
            window.tip?.("已保存服务器版本快照");
          } catch (error) {
            window.tip?.(error.message);
          }
        }, 120);
      }
    }, true);

    const removePrivateEntries = () => {
      document.querySelectorAll('[data-a="go:prompts"],[data-a="go:settings"]').forEach((el) => {
        el.style.display = "none";
      });
      document.querySelectorAll(".cmd-item").forEach((el) => {
        const text = el.textContent || "";
        if (text.includes("提示词包") || text.includes("导入提示词")) el.remove();
      });
    };
    new MutationObserver(removePrivateEntries).observe(document.body, {
      childList: true,
      subtree: true,
    });
    removePrivateEntries();

    setStatus("已连接，改动自动保存");
    flush(true);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => setTimeout(installHooks, 0));
  } else {
    setTimeout(installHooks, 0);
  }

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden" && dirty) {
      const payload = currentPayload();
      if (!payload) return;
      fetch(`/api/projects/${projectId}/workbench`, {
        method: "PUT",
        keepalive: true,
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": boot.csrf },
        body: JSON.stringify(payload),
      }).catch(() => {});
    }
  });
})();
