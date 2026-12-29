// The Plugins & Tools view. Plugin text comes from other people, so it is only
// ever shown as plain text.
window.ArExtensions = (() => {
  const base = "/admin/api/extensions";
  const el = (id) => document.getElementById(id);
  const TRUST = "It can run code on this computer with your access. Install it only if you trust who made it.";
  const TOOL_STATUS = {
    connected: ["Connected", "ok"],
    failed: ["Not connected", "error"],
    sign_in: ["Needs sign-in", "warn"],
  };
  let overview = null;
  let overviewRequest = 0;
  let searchRequest = 0;
  let searchTimer = null;
  let action = null;
  let busy = false;
  const toolStatus = new Map();

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text) element.textContent = text;
    return element;
  }

  function button(label, className, onClick, accessibleName = label) {
    const element = node("button", className, label);
    element.type = "button";
    element.setAttribute("aria-label", accessibleName);
    element.addEventListener("click", onClick);
    return element;
  }

  function chip(label, kind = "") {
    return node("span", `extension-chip ${kind}`.trim(), label);
  }

  function externalLink(href, label) {
    const link = node("a", "", label);
    link.href = href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    return link;
  }

  function message(id, text, kind = "") {
    const element = el(id);
    element.textContent = text;
    element.className = `message-area ${kind}`.trim();
    element.hidden = !text;
  }

  function post(path, id) {
    return api(`${base}/${path}`, { method: "POST", body: JSON.stringify(id === undefined ? {} : { id }) });
  }

  function statusChip(name) {
    const status = TOOL_STATUS[toolStatus.get(name)];
    return status ? chip(...status) : null;
  }

  function renderApps() {
    el("extensionApps").replaceChildren(...overview.apps.map((app) => {
      const card = node("article", "provider-card extension-card");
      card.dataset.app = app.id;
      const title = node("div", "extension-title");
      title.append(node("strong", "", app.title));
      if (app.installed) title.append(statusChip(app.tool) || chip("Added", "ok"));
      const maker = node("p", "extension-source", "By ");
      maker.append(externalLink(app.homepage, app.publisher));
      card.append(title, node("p", "extension-text", app.description), maker);
      if (app.problem && !app.installed) card.append(node("p", "extension-problem", app.problem));
      const actions = node("div", "provider-actions");
      if (app.installed) {
        actions.append(button("How to use", "secondary-button", () => showSteps(app), `How to use ${app.title}`));
      } else {
        const connect = button("Connect", "primary-button", () => confirmApp(app), `Connect ${app.title}`);
        connect.disabled = Boolean(app.problem) || !overview.claude;
        actions.append(connect);
      }
      card.append(actions);
      return card;
    }));
  }

  function installedRow(name, chips, buttons) {
    const row = node("li", "extension-row");
    row.dataset.installed = name;
    const text = node("div", "extension-row-text");
    const title = node("div", "extension-title");
    title.append(node("strong", "", name), ...chips.filter(Boolean));
    text.append(title);
    const actions = node("div", "extension-row-actions");
    actions.append(...buttons);
    row.append(text, actions);
    return row;
  }

  function renderInstalled() {
    const rows = overview.plugins.map((plugin) => {
      const name = plugin.id.split("@")[0];
      const toggle = plugin.enabled ? "disable" : "enable";
      return installedRow(name, [
        chip("Plugin"),
        plugin.enabled ? chip("On", "ok") : chip("Off"),
      ], [
        button(plugin.enabled ? "Turn off" : "Turn on", "secondary-button", (event) => {
          void change(event.currentTarget, () => post(`plugins/${toggle}`, plugin.id));
        }, `Turn ${plugin.enabled ? "off" : "on"} ${name}`),
        button("Remove", "secondary-button", () => confirmRemove(name, () => post("plugins/uninstall", plugin.id)), `Remove ${name}`),
      ]);
    });
    rows.push(...overview.tools.map((tool) => installedRow(tool.name, [
      chip(tool.kind === "website" ? "Online tool" : "Tool"),
      statusChip(tool.name),
    ], [
      button("Check", "secondary-button", (event) => {
        void change(event.currentTarget, async () => {
          toolStatus.set(tool.name, (await post("tools/check", tool.name)).status);
        }, "Checking…");
      }, `Check ${tool.name}`),
      button("Remove", "secondary-button", () => confirmRemove(tool.name, async () => {
        await post("tools/remove", tool.name);
        toolStatus.delete(tool.name);
      }), `Remove ${tool.name}`),
    ])));
    el("extensionInstalled").replaceChildren(...rows);
    el("extensionInstalledEmpty").hidden = rows.length > 0;
  }

  function renderNotice() {
    if (!overview.claude) {
      message("extensionNotice", "Claude Code was not found. Run the AnyRoute install command again and let it install Claude Code.", "warn");
    } else if (!overview.git) {
      message("extensionNotice", "Plugins need Git. Install it from git-scm.com and restart AnyRoute. The apps below work without it.", "warn");
    } else {
      message("extensionNotice", "");
    }
  }

  async function refresh() {
    const request = ++overviewRequest;
    if (!overview) message("extensionNotice", "Loading…");
    el("retryExtensions").hidden = true;
    try {
      const result = await api(base);
      if (request !== overviewRequest) return;
      overview = result;
      renderNotice();
      renderApps();
      renderInstalled();
    } catch (error) {
      if (request !== overviewRequest) return;
      message("extensionNotice", error.message, "error");
      el("retryExtensions").hidden = false;
    }
  }

  async function search() {
    clearTimeout(searchTimer);
    if (!overview?.claude) return;
    const request = ++searchRequest;
    const query = el("extensionSearch").value.trim();
    el("extensionSearchCount").textContent = "Searching…";
    try {
      const result = await api(`${base}/search?q=${encodeURIComponent(query)}`);
      if (request !== searchRequest) return;
      message("extensionSearchMessage", "");
      el("extensionSetup").hidden = result.official;
      el("extensionSearchArea").hidden = !result.ready;
      // The community list has no popular ones to suggest, so wait for a search.
      const shown = query || result.official ? result.results : [];
      const total = result.total.toLocaleString("en-US");
      el("extensionSearchCount").textContent = shown.length && result.total > shown.length
        ? `First ${shown.length} of ${total}`
        : `${total} ${result.total === 1 ? "plugin" : "plugins"}`;
      renderResults(shown);
    } catch (error) {
      if (request !== searchRequest) return;
      el("extensionSearchCount").textContent = "";
      message("extensionSearchMessage", error.message, "error");
    }
  }

  function renderResults(results) {
    const installed = new Set(overview.plugins.map((plugin) => plugin.id));
    el("extensionResults").replaceChildren(...results.map((plugin) => {
      const row = node("li", "extension-row");
      row.dataset.plugin = plugin.id;
      const text = node("div", "extension-row-text");
      const title = node("div", "extension-title");
      title.append(node("strong", "", plugin.name), plugin.official ? chip("Anthropic's list", "ok") : chip("Community"));
      if (plugin.installs) title.append(chip(`${plugin.installs.toLocaleString("en-US")} installs`));
      text.append(title, node("p", "extension-text", plugin.description || "No description."));
      const actions = node("div", "extension-row-actions");
      if (installed.has(plugin.id)) {
        actions.append(chip("Installed", "ok"));
      } else {
        const install = button("Install", "primary-button", () => confirmPlugin(plugin), `Install ${plugin.name}`);
        install.disabled = !overview.git;
        actions.append(install);
      }
      row.append(text, actions);
      return row;
    }));
  }

  // Row buttons: one change at a time, then show the real state again.
  async function change(control, operation, label = "Working…") {
    if (busy) return;
    busy = true;
    const text = control.textContent;
    control.disabled = true;
    control.textContent = label;
    try {
      await operation();
      await refresh();
    } catch (error) {
      message("extensionNotice", error.message, "error");
      control.disabled = false;
      control.textContent = text;
    } finally {
      busy = false;
    }
  }

  function openDialog({ title, text, steps = [], source = null, confirm = null, working = "", run = null }) {
    if (busy) return;
    action = run ? { run, working } : null;
    el("extensionDialogTitle").textContent = title;
    el("extensionDialogText").textContent = text;
    el("extensionDialogSteps").replaceChildren(...steps.map((step) => node("li", "", step)));
    el("extensionDialogSteps").hidden = !steps.length;
    el("extensionDialogSource").replaceChildren(...(source ? [document.createTextNode("Source: "), source] : []));
    el("extensionDialogSource").hidden = !source;
    message("extensionDialogMessage", "");
    const confirmButton = el("confirmExtensionDialog");
    confirmButton.hidden = !confirm;
    confirmButton.disabled = false;
    confirmButton.textContent = confirm || "";
    el("cancelExtensionDialog").textContent = confirm ? "Cancel" : "Close";
    if (!el("extensionDialog").open) el("extensionDialog").showModal();
  }

  async function runDialog() {
    if (busy || !action) return;
    const { run, working } = action;
    busy = true;
    el("confirmExtensionDialog").disabled = true;
    message("extensionDialogMessage", working);
    let done;
    try {
      done = await run();
    } catch (error) {
      message("extensionDialogMessage", error.message, "error");
      el("confirmExtensionDialog").disabled = false;
      return;
    } finally {
      busy = false;
    }
    await refresh();
    void search();
    if (done) {
      openDialog(done);
      message("extensionDialogMessage", done.message, done.kind);
    } else {
      el("extensionDialog").close();
    }
  }

  function confirmPlugin(plugin) {
    const source = plugin.repository
      ? externalLink(`https://github.com/${plugin.repository}`, `github.com/${plugin.repository}`)
      : document.createTextNode("not a GitHub address, so check it yourself first");
    openDialog({
      title: `Install ${plugin.name}?`,
      text: TRUST,
      source,
      confirm: "Install",
      working: "Installing… This can take a minute.",
      run: async () => {
        await post("plugins/install", plugin.id);
        return {
          title: plugin.name,
          text: "Start a new chat in Claude Code to use it.",
          message: "Installed.",
          kind: "ok",
        };
      },
    });
  }

  function confirmApp(app) {
    openDialog({
      title: `Connect ${app.title}?`,
      text: `${app.description} ${TRUST}`,
      steps: app.steps,
      source: externalLink(app.homepage, app.homepage.replace("https://", "")),
      confirm: "Connect",
      working: "Connecting… The first time can take a few minutes.",
      run: async () => {
        const { status } = await post("apps/connect", app.id);
        toolStatus.set(app.tool, status);
        const connected = status === "connected";
        return {
          title: app.title,
          text: "Start a new chat in Claude Code to use it. Name the app in your request.",
          steps: app.steps,
          message: connected ? "Connected." : "Added, but Claude Code could not reach it yet. Follow these steps, then click Check in the Installed list.",
          kind: connected ? "ok" : "warn",
        };
      },
    });
  }

  function showSteps(app) {
    openDialog({
      title: `Use ${app.title}`,
      text: "Start a new chat in Claude Code and name the app in your request.",
      steps: app.steps,
      source: externalLink(app.homepage, app.homepage.replace("https://", "")),
    });
  }

  function confirmRemove(name, run) {
    openDialog({
      title: `Remove ${name}?`,
      text: "Claude Code will not be able to use it any more. Its saved settings, including any keys, are removed too.",
      confirm: "Remove",
      working: "Removing…",
      run: async () => { await run(); },
    });
  }

  const dialog = el("extensionDialog");
  const close = () => { if (!busy) dialog.close(); };
  el("closeExtensionDialog").addEventListener("click", close);
  el("cancelExtensionDialog").addEventListener("click", close);
  dialog.addEventListener("cancel", (event) => { if (busy) event.preventDefault(); });
  el("confirmExtensionDialog").addEventListener("click", runDialog);
  el("retryExtensions").addEventListener("click", () => window.ArExtensions.open());
  el("loadExtensionList").addEventListener("click", async (event) => {
    if (busy) return;
    const control = event.currentTarget;
    busy = true;
    control.disabled = true;
    control.textContent = "Downloading…";
    message("extensionSearchMessage", "");
    try {
      await post("marketplace");
      await search();
    } catch (error) {
      message("extensionSearchMessage", error.message, "error");
    } finally {
      busy = false;
      control.disabled = false;
      control.textContent = "Get Anthropic's list";
    }
  });
  window.ArFormControls.configure(el("extensionSearch"));
  el("extensionSearch").addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(search, 250);
  });

  return {
    async open() {
      await refresh();
      await search();
    },
  };
})();
