// UI09 lives in one retained document. Opening the board never recreates an editor
// or promotes a selected historical result to a new action's recording.
function install() {
  const byId = id => document.getElementById(id);
  const nav = byId("flModes");
  if (!nav || byId("flWorkflow")) return;
  const modes = {body: byId("flBody"), hands: byId("flHands"), lidar: byId("flLidar")};
  const key = "flowlab-workspace";
  const remember = choice => {
    try {
      localStorage.setItem(key, choice);
      if (choice !== "workflow") localStorage.setItem(key + "-capture", choice);
    } catch { /* Session-only storage is sufficient. */ }
  };
  const style = document.createElement("style");
  style.textContent = `
    #flModes #flWorkflow {
      display:inline-flex; gap:6px; align-items:center; margin-right:3px; padding-inline:11px;
      font-weight:600; color:var(--active); background:color-mix(in srgb,var(--active) 9%,transparent);
      border:1px solid color-mix(in srgb,var(--active) 36%,transparent); border-radius:4px;
      align-self:center; height:25px;
    }
    :root[data-theme=dark] #flModes #flWorkflow {color:#b4d6ff;background:#25384b;border-color:#446282}
    #flModes #flWorkflow:hover {color:var(--text);background:var(--line)}
    #flWorkflowWindow {
      position:fixed; inset:0; padding:0; margin:0; width:100%; height:100%;
      max-width:none; max-height:none; border:none; background:var(--bg); color:var(--text);
      overflow:hidden;
    }
    #flWorkflowWindow::backdrop {background:var(--bg)}
    #flWorkflowFrame {width:100%;height:100%;display:block;border:none}
    #flWorkflowFail {position:absolute;inset:0;display:grid;place-content:center;gap:14px;
      background:var(--bg);font:13px var(--font)}
    #flWorkflowFail[hidden],#flWorkflowGoal[hidden] {display:none}
    #flWorkflowGoal {
      display:flex; align-items:center; gap:10px; font:12px var(--font);
      color:var(--muted); border-top:1px solid var(--line); padding:4px 12px;
      background:color-mix(in srgb,var(--active) 12%,var(--editor-head));
    }
    #flWorkflowGoal b {min-width:0;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;
      font-weight:600;color:var(--text)}
    #flWorkflowGoal span,#flWorkflowGoal button {flex:none}
    #flWorkflowGoal button,#flWorkflowFail button {
      background:transparent;color:var(--text);cursor:pointer;font:inherit;
      padding:3px 8px;border:1px solid var(--line);border-radius:4px
    }
    #flWorkflowGoal button:first-of-type {background:var(--active);color:white;border-color:transparent;margin-left:auto}
    #flWorkflowGoal button:hover,#flWorkflowFail button:hover {filter:brightness(1.2)}
    @media (max-width:1310px) {
      #flModes button {padding-inline:8px}
      .topbar-actions :is(#modelInfo,#runtimeInfo) {display:none}
    }
    @media (max-width:1120px) {
      #flModes svg {display:none}
      #flModes #flWorkflow {padding-inline:7px}
    }
    @media (max-width:980px) {
      .topbar .topbar-inner {height:auto;flex-wrap:wrap;gap:3px 6px;min-height:30px}
      .topbar .brand {min-height:30px;flex-wrap:wrap;gap:3px 5px}
      .topbar .topbar-actions {margin-left:auto}
      #flModes {height:30px;align-self:center;margin-left:0}
      #flModes button {padding-inline:5px}
    }
    @media (max-width:640px) {#flWorkflowGoal .fl-instruction {display:none}}
  `;
  document.head.append(style);
  const button = document.createElement("button");
  button.type = "button";
  button.id = "flWorkflow";
  button.setAttribute("aria-haspopup", "dialog");
  button.setAttribute("aria-controls", "flWorkflowWindow");
  button.innerHTML = '<svg aria-hidden="true" viewBox="0 0 20 20"><rect x="2" y="3" width="16" height="14" rx="2"/><path d="M2 7h16M7 7v10m3-7h5m-5 3h3"/></svg>动画工作台';
  nav.prepend(button);

  const dialog = document.createElement("dialog");
  dialog.id = "flWorkflowWindow";
  dialog.setAttribute("aria-label", "动画工作台");
  dialog.innerHTML = '<div id="flWorkflowFail" role="alert" hidden><span>动画工作台暂时无法打开，动捕编辑器仍可使用。</span><button type="button">返回动捕</button></div>';
  const fail = dialog.firstElementChild;
  document.body.append(dialog);

  const goal = document.createElement("div");
  goal.id = "flWorkflowGoal";
  goal.hidden = true;
  goal.innerHTML = '<span>当前动作</span><b dir="auto" aria-live="polite"></b><span class="fl-instruction">完成动捕后，返回工作台选择要关联的任务</span><button type="button">返回工作台</button><button type="button" title="取消本次提示，不影响动作或任务" aria-label="取消当前动作提示">×</button>';
  nav.closest(".topbar").append(goal);
  let frame = null, target = null;
  const activeMode = () => Object.keys(modes).find(k => modes[k].getAttribute("aria-pressed") === "true") || "body";
  const ready = () => {
    try {
      return frame?.contentWindow.location.origin === location.origin &&
        frame.contentWindow.location.pathname === "/workflow/" &&
        frame.contentDocument.querySelector('[data-do="close"]');
    } catch { return false; }
  };
  function open() {
    if (dialog.open || document.querySelector("dialog:modal")) return;
    // Pause both transports, including the skeleton-only playback clock.
    for (const prefix of ["","h_"]) {
      const icon = byId(prefix+"iconPause");
      if (icon && !icon.classList.contains("hidden")) byId(prefix+"btnPlay")?.click();
    }
    document.querySelectorAll("video,audio").forEach(el => el.pause());
    document.querySelectorAll(".editor-menu[open]").forEach(menu => menu.open = false);
    dialog.showModal();
    if (!frame || !fail.hidden) {
      fail.hidden = true;
      frame?.remove();
      frame = document.createElement("iframe");
      frame.id = "flWorkflowFrame";
      frame.title = "动画工作台";
      frame.src = "/workflow/";
      frame.addEventListener("load", () => {
        fail.hidden = Boolean(ready());
        if (!fail.hidden) fail.querySelector("button").focus();
        else if (dialog.open) frame.focus();
      });
      dialog.prepend(frame);
    } else if (ready()) {
      // Never replace the board or reset its form fields. Linking is explicit in the board.
      if (!frame.contentDocument.querySelector("dialog[open]")) {
        frame.contentWindow.postMessage({type:"flowlab:return",actionId:target?.actionId || "",mode:activeMode()},location.origin);
      }
      frame.focus();
    }
    if (target) { target = null; goal.hidden = true; }
    remember(activeMode());
    remember("workflow");
  }
  function close() {
    if (!dialog.open) return;
    if (ready()) {
      frame.contentDocument.querySelectorAll("video,audio").forEach(el => el.pause());
      frame.contentWindow.postMessage({type:"flowlab:hide"},location.origin);
    }
    dialog.close();
    button.focus({preventScroll:true});
    remember(activeMode());
  }
  button.onclick = goal.querySelector("button").onclick = open;
  goal.lastElementChild.onclick = () => {
    target = null;
    goal.hidden = true;
    button.focus({preventScroll:true});
  };
  fail.querySelector("button").onclick = close;
  dialog.addEventListener("cancel", e => {
    e.preventDefault();
    if (!ready() || !frame.contentDocument.querySelector("dialog[open]")) close();
  });
  window.addEventListener("message", e => {
    if (!dialog.open || e.origin !== location.origin || e.source !== frame?.contentWindow || !ready()) return;
    const data = e.data;
    if (!data || typeof data !== "object" || frame.contentDocument.querySelector("dialog[open]")) return;
    if (data.type === "flowlab:close") { close(); return; }
    if (data.type !== "flowlab:mode" || typeof data.mode !== "string" || !Object.hasOwn(modes,data.mode)) return;
    const next = modes[data.mode];
    if (!next || next.disabled) return;
    close();
    next.click();
    next.focus({preventScroll:true});
    if (typeof data.actionId === "string" && data.actionId.trim() && data.actionId.length <= 256) {
      target = {actionId:data.actionId};
      const name = typeof data.title === "string" ? data.title.trim().slice(0,240) : "";
      const label = goal.querySelector("b");
      label.title = label.textContent = name || data.actionId;
      goal.hidden = false;
    }
  });
  for (const [choice,el] of Object.entries(modes)) {
    el.addEventListener("click", () => remember(choice));
  }
  let previous, capture;
  try {
    previous = localStorage.getItem(key);
    capture = previous === "workflow" ? localStorage.getItem(key + "-capture") : previous;
  } catch { return; }
  if (capture && Object.hasOwn(modes,capture) && capture !== activeMode()) modes[capture].click();
  if (previous === "workflow") open();
}

// The UI01 module materializes #flModes from a template during module evaluation.
if (document.readyState === "complete" || document.getElementById("flModes")) install();
else document.addEventListener("DOMContentLoaded", install, {once:true});
