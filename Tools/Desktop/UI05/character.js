// Body-only shortcut. Keep actor selection, mapping and export in FlowHMR's own editor.
import { $, show } from "/static/js/utils.js";
import { appError, localize, t } from "/static/js/i18n.js";
import * as api from "/static/js/api.js";

const sheet = document.createElement("link");
sheet.rel = "stylesheet";
sheet.href = "/hands/body/character.css";
document.head.append(sheet);
const card = document.createElement("section");
card.id = "bodyCharacter";
card.className = "card";
card.setAttribute("aria-label", "角色模型");
card.innerHTML = `
  <div class="card-head">
    <h3 class="card-title editor-title"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="3.5" r="2"/><path d="M1.5 6 8 8l6.5-2M8 8v2l-3.5 4.5M8 10l3.5 4.5"/></svg>角色模型</h3>
    <button type="button" class="link-btn" id="bodyLibrary" aria-haspopup="dialog">角色库</button>
  </div>
  <div id="bodyModelStatus" role="status"></div>
  <button type="button" id="bodyUse" class="btn-primary small block hidden" aria-haspopup="dialog">选用此角色</button>
  <button type="button" id="bodyImport" class="btn-secondary small block" aria-describedby="bodyFormats" aria-haspopup="dialog">
    <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 11V2m-4 4 4-4 4 4M2 10v4h12v-4"/></svg>导入角色模型
  </button>
  <input type="file" id="bodyModelFile" accept=".fbx,.vrm,.pmx" hidden>
  <p id="bodyFormats">带蒙皮的 FBX、VRM 或 PMX <span>≤ 256 MB</span></p>
  <p id="bodyOverlayHint" class="hidden">叠加的是原动作骨架。取消勾选「骨架」可单看角色。</p>
  <p id="bodyModelHint"></p>
  <p class="error hidden" id="bodyModelError" role="alert"></p>`;
$("personCard").before(card);

const preview = $("previewCharacter"), dialog = $("previewCharacterDialog");
const browse = $("characterBrowse"), input = $("bodyModelFile");
const ready = () => !preview.classList.contains("hidden");
let pending = null, busy = false;

function display() {
  const canApply = ready();
  show("bodyOverlayHint", canApply && !$("retargetCurrent").classList.contains("hidden")
    && $("optSkeleton").checked && $("optSkin").checked);
  show("bodyLibrary", canApply);
  show("bodyUse", canApply && !!pending);
  $("bodyImport").disabled = $("bodyLibrary").disabled = $("bodyUse").disabled = busy;
  const status = $("bodyModelStatus");
  status.textContent = busy ? "正在读取角色模型…" :
    pending ? (pending.id ? "已入库 · " : "待应用 · ") + pending.name :
    canApply ? $("viewportObject").textContent.split(" | ").at(-1) : "";
  status.title = status.textContent;
  $("bodyModelHint").textContent = canApply
    ? "自定义角色可预览和导出动作。一键生成 UE 动画仍用 Manny。"
    : pending ? "生成 3D 动作或打开历史任务后，点「选用此角色」。"
              : "可先导入角色，再生成 3D 动作或打开历史任务。";
}
function warn(message = "") {
  $("bodyModelError").textContent = message;
  show("bodyModelError", !!message);
}
const state = new MutationObserver(display);
state.observe(preview, { attributes: true, attributeFilter: ["class"] });
state.observe($("retargetCurrent"), { attributes: true, attributeFilter: ["class"] });
$("optSkeleton").addEventListener("change", display);
$("optSkin").addEventListener("change", display);
state.observe($("viewportObject"), { childList: true, characterData: true, subtree: true });
display();

// The dialog refreshes its catalog asynchronously and disables its controls during restoration.
function openEditor(action) {
  warn();
  if (!ready() || dialog.open) return;
  preview.click();
  if (!dialog.open || !action) return;
  function select() {
    if (dialog.open && browse.disabled) return;
    watcher.disconnect();
    if (!dialog.open) return;
    if (action === "browse") {
      // For group jobs the person must be chosen before the file.
      if ($("characterActor").options.length < 2) browse.click();
    } else if (pending?.file) {
      const transfer = new DataTransfer();
      transfer.items.add(pending.file);
      $("characterModelFile").files = transfer.files;
      $("characterModelFile").dispatchEvent(new Event("change"));
    } else if (pending?.id) {
      const tile = Array.from($("characterLibraryGrid").children)
        .find(item => item.dataset.characterId === pending.id);
      if (tile) tile.click();
      else {
        pending = null;
        display();
        warn("角色库中找不到这个模型，请重新导入。");
      }
    }
  }
  const watcher = new MutationObserver(select);
  watcher.observe(browse, { attributes: true, attributeFilter: ["disabled"] });
  watcher.observe(dialog, { attributes: true, attributeFilter: ["open"] });
  select();
}
$("bodyLibrary").onclick = () => openEditor();
$("bodyUse").onclick = () => openEditor("pending");
dialog.addEventListener("close", () => {
  if (["apply", "restore"].includes(dialog.returnValue)) pending = null;
  display();
});
$("retargetDialog").addEventListener("close", event => {
  if (event.target.returnValue === "saved") {
    pending = null;
    display();
  }
});

// Without motion there is no actor to bind. Parse first so invalid files never reach the
// library, and the desktop ticket includes the external textures the loader actually used.
async function stage(choice, file) {
  const name = choice?.name ?? file?.name;
  const kind = /\.(fbx|vrm|pmx)$/i.exec(name)?.[1].toLowerCase();
  if (!kind || (choice && !choice.ticket) || (file && (!file.size || file.size > 256 * 1024 ** 2)))
    throw appError("server.character_picker_invalid");
  const load = kind === "fbx" ? (await import("/static/js/fbx-character-asset.js")).loadFbxCharacter
    : kind === "vrm" ? (await import("/static/js/vrm-asset.js")).loadVrmCharacter
    : (await import("/static/js/pmx-asset.js")).loadPmxAsset;
  const options = {};
  if (choice) {
    file = await api.getCharacterFile(choice);
    options.readTexture = path => api.getCharacterTexture(choice.ticket, path);
    options.textureUrl = path => api.characterResourceUrl(choice.ticket, path);
  }
  const asset = await load([file], file, options);
  try {
    if (choice) {
      const item = await api.saveLibraryCharacter(choice.ticket, asset.name);
      pending = { name, id: item.id };
    } else {
      pending = { name, file }; // Browser-only selection lives until this page is closed.
    }
    const { missing, failed } = asset.textureReport;
    if (missing + failed) warn(t("character.textures", { count: missing + failed }));
  } finally {
    asset.dispose();
  }
}
async function prepare(file) {
  warn();
  busy = true;
  display();
  try {
    const choice = file ? null : await window.pywebview.api.choose_character_file();
    if (!choice && !file) return;
    if (choice?.error_code) throw appError("server." + choice.error_code);
    await stage(choice, file);
  } catch (error) {
    if (error.code === "invalid_scale") {
      warn("FBX 骨架尺寸异常。请核对导出单位，或使用已适配的角色文件。");
      return;
    }
    const code = error.name === "FbxCharacterError" ? "character.fbx_" + error.code : "";
    warn(t(code, {}, localize(error)));
  } finally {
    busy = false;
    display();
  }
}
input.onchange = () => {
  const file = input.files[0];
  input.value = "";
  if (file) void prepare(file);
};
$("bodyImport").onclick = () => {
  if (ready()) openEditor("browse");
  else if (window.pywebview?.api?.choose_character_file) void prepare();
  else input.click();
};
