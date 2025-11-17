(() => {
  const state = {
    session: null,
    isSaving: false,
    editingSectionId: null,
  };

  const selectors = {
    sessionForm: document.getElementById("session-form"),
    sessionStatus: document.getElementById("session-status"),
    outlineSection: document.getElementById("outline-section"),
    outlineContainer: document.getElementById("outline-container"),
    addChapter: document.getElementById("add-chapter"),
    saveOutline: document.getElementById("save-outline"),
    startDrafting: document.getElementById("start-drafting"),
    sessionStatusBadge: document.getElementById("session-status-badge"),
    draftingSection: document.getElementById("drafting-section"),
    draftingProgress: document.getElementById("drafting-progress"),
    currentSectionPanel: document.getElementById("current-section-panel"),
    currentSectionTitle: document.getElementById("current-section-title"),
    currentSectionGoals: document.getElementById("current-section-goals"),
    draftingEmpty: document.getElementById("drafting-empty"),
    sectionForm: document.getElementById("section-form"),
    reportOutput: document.getElementById("report-output"),
    reportContent: document.getElementById("report-content"),
    copyReport: document.getElementById("copy-report"),
    downloadDocx: document.getElementById("download-docx"),
    editSectionCard: document.getElementById("edit-section"),
    editSectionBadge: document.getElementById("edit-section-badge"),
    editSectionContext: document.getElementById("edit-section-context"),
    manualContent: document.getElementById("manual-content"),
    saveManualEdit: document.getElementById("save-manual-edit"),
    cancelEdit: document.getElementById("cancel-edit"),
    editInstructions: document.getElementById("edit-instructions"),
    editDataSources: document.getElementById("edit-data-sources"),
    regenerateSection: document.getElementById("regenerate-section"),
    toast: document.getElementById("toast"),
  };

  function showToast(message, { isError = false } = {}) {
    const { toast } = selectors;
    toast.textContent = message;
    toast.classList.remove("hidden", "error");
    if (isError) {
      toast.classList.add("error");
    }
    setTimeout(() => toast.classList.add("hidden"), 3500);
  }

  function getCsrfToken() {
    const cookieValue = document.cookie
      .split("; ")
      .find((row) => row.startsWith("csrftoken="));
    return cookieValue ? decodeURIComponent(cookieValue.split("=")[1]) : "";
  }

  async function apiRequest(url, options = {}) {
    const headers = options.headers ? { ...options.headers } : {};
    if (options.method && options.method.toUpperCase() !== "GET") {
      headers["X-CSRFToken"] = getCsrfToken();
    }
    headers["Accept"] = "application/json";
    if (options.body && !(options.body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
    }
    const response = await fetch(url, { ...options, headers });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const message = data.error || `Request failed with ${response.status}`;
      throw new Error(message);
    }
    return data;
  }

  function createSectionElement(chapterIndex, sectionIndex, section, disabled) {
    const wrapper = document.createElement("div");
    wrapper.className = "section-item";
    wrapper.dataset.chapterIndex = String(chapterIndex);
    wrapper.dataset.sectionIndex = String(sectionIndex);

    const header = document.createElement("div");
    header.className = "section-item-header";
    header.textContent = `Section ${sectionIndex + 1}`;
    if (!disabled) {
      const removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.className = "danger small";
      removeBtn.dataset.action = "remove-section";
      removeBtn.textContent = "Remove";
      header.appendChild(removeBtn);
    }
    wrapper.appendChild(header);

    const titleLabel = document.createElement("label");
    titleLabel.textContent = "Section title";
    const titleInput = document.createElement("input");
    titleInput.type = "text";
    titleInput.name = "section-title";
    titleInput.value = section.title || "";
    titleInput.required = true;
    titleInput.disabled = disabled;
    titleLabel.appendChild(titleInput);
    wrapper.appendChild(titleLabel);

    const goalsLabel = document.createElement("label");
    goalsLabel.textContent = "Key goals or talking points";
    const goalsTextarea = document.createElement("textarea");
    goalsTextarea.name = "section-goals";
    goalsTextarea.rows = 3;
    goalsTextarea.value = section.goals || "";
    goalsTextarea.disabled = disabled;
    goalsLabel.appendChild(goalsTextarea);
    wrapper.appendChild(goalsLabel);

    return wrapper;
  }

  function createChapterElement(chapter, chapterIndex, disabled) {
    const chapterEl = document.createElement("div");
    chapterEl.className = "chapter-item";
    chapterEl.dataset.chapterIndex = String(chapterIndex);

    const header = document.createElement("div");
    header.className = "chapter-header";
    const heading = document.createElement("h3");
    heading.textContent = `Chapter ${chapterIndex + 1}`;
    header.appendChild(heading);

    if (!disabled) {
      const removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.className = "danger small";
      removeBtn.dataset.action = "remove-chapter";
      removeBtn.textContent = "Remove Chapter";
      header.appendChild(removeBtn);
    }

    chapterEl.appendChild(header);

    const fields = document.createElement("div");
    fields.className = "chapter-fields";

    const titleLabel = document.createElement("label");
    titleLabel.textContent = "Chapter title";
    const titleInput = document.createElement("input");
    titleInput.type = "text";
    titleInput.name = "chapter-title";
    titleInput.value = chapter.title || "";
    titleInput.required = true;
    titleInput.disabled = disabled;
    titleLabel.appendChild(titleInput);
    fields.appendChild(titleLabel);

    const summaryLabel = document.createElement("label");
    summaryLabel.textContent = "Chapter focus";
    const summaryTextarea = document.createElement("textarea");
    summaryTextarea.name = "chapter-summary";
    summaryTextarea.rows = 3;
    summaryTextarea.value = chapter.summary || "";
    summaryTextarea.disabled = disabled;
    summaryLabel.appendChild(summaryTextarea);
    fields.appendChild(summaryLabel);

    chapterEl.appendChild(fields);

    const sectionList = document.createElement("div");
    sectionList.className = "section-list";
    chapter.sections
      .filter(Boolean)
      .forEach((section, sectionIndex) => {
        sectionList.appendChild(
          createSectionElement(chapterIndex, sectionIndex, section, disabled)
        );
      });

    chapterEl.appendChild(sectionList);

    if (!disabled) {
      const addSectionBtn = document.createElement("button");
      addSectionBtn.type = "button";
      addSectionBtn.className = "secondary small add-section-btn";
      addSectionBtn.dataset.action = "add-section";
      addSectionBtn.textContent = "Add Section";
      chapterEl.appendChild(addSectionBtn);
    }

    return chapterEl;
  }

  function renderOutline() {
    const { session } = state;
    const {
      outlineSection,
      outlineContainer,
      sessionStatusBadge,
      startDrafting,
      saveOutline,
      addChapter,
    } = selectors;
    if (!session) {
      outlineSection.classList.add("hidden");
      return;
    }
    outlineSection.classList.remove("hidden");
    const statusLabel = session.status.replaceAll("_", " ");
    sessionStatusBadge.textContent = statusLabel;
    const outlineLocked = ["drafting", "complete"].includes(session.status);
    outlineContainer.innerHTML = "";
    session.chapters.forEach((chapter, index) => {
      outlineContainer.appendChild(
        createChapterElement(
          {
            title: chapter.title,
            summary: chapter.summary,
            sections:
              chapter.sections && chapter.sections.length
                ? chapter.sections
                : [{ title: "", goals: "" }],
          },
          index,
          outlineLocked
        )
      );
    });
    addChapter.disabled = outlineLocked;
    saveOutline.disabled = outlineLocked;
    startDrafting.disabled = !["outline_pending", "outline_review"].includes(
      session.status
    );
  }

  function collectOutlineData() {
    const chapters = Array.from(
      selectors.outlineContainer.querySelectorAll(".chapter-item")
    ).map((chapterEl) => {
      const titleInput = chapterEl.querySelector('input[name="chapter-title"]');
      const summaryTextarea = chapterEl.querySelector(
        'textarea[name="chapter-summary"]'
      );
      const sections = Array.from(
        chapterEl.querySelectorAll(".section-item")
      ).map((sectionEl) => {
        const sectionTitle = sectionEl.querySelector(
          'input[name="section-title"]'
        );
        const goalsTextarea = sectionEl.querySelector(
          'textarea[name="section-goals"]'
        );
        return {
          title: sectionTitle ? sectionTitle.value.trim() : "",
          goals: goalsTextarea ? goalsTextarea.value.trim() : "",
        };
      });
      return {
        title: titleInput ? titleInput.value.trim() : "",
        summary: summaryTextarea ? summaryTextarea.value.trim() : "",
        sections,
      };
    });
    return { chapters };
  }

  function findSectionMeta(sectionId) {
    if (!state.session) return null;
    for (let chapterIndex = 0; chapterIndex < state.session.chapters.length; chapterIndex += 1) {
      const chapter = state.session.chapters[chapterIndex];
      for (let sectionIndex = 0; sectionIndex < chapter.sections.length; sectionIndex += 1) {
        const section = chapter.sections[sectionIndex];
        if (Number(section.id) === Number(sectionId)) {
          return { chapter, section, chapterIndex, sectionIndex };
        }
      }
    }
    return null;
  }

  function closeEditSection() {
    state.editingSectionId = null;
    selectors.editSectionCard.classList.add("hidden");
    selectors.editSectionCard.dataset.sectionId = "";
  }

  function openEditSection(sectionId, { focus = "manual" } = {}) {
    const meta = findSectionMeta(sectionId);
    if (!meta) {
      closeEditSection();
      showToast("Unable to load section details.", { isError: true });
      return;
    }

    state.editingSectionId = sectionId;
    selectors.editSectionCard.dataset.sectionId = String(sectionId);
    selectors.editSectionCard.classList.remove("hidden");

    const chapterLabel = `Chapter ${meta.chapterIndex + 1}`;
    const sectionLabel = `Section ${meta.sectionIndex + 1}`;
    selectors.editSectionBadge.textContent = `${chapterLabel} · ${sectionLabel}`;
    selectors.editSectionContext.textContent = `${meta.chapter.title}: ${meta.section.title}`;
    selectors.manualContent.value = meta.section.content || "";
    selectors.editInstructions.value = meta.section.instructions || "";
    selectors.editDataSources.value = (meta.section.data_sources || []).join("\n");

    if (focus === "ai") {
      setTimeout(() => selectors.editInstructions.focus(), 0);
    } else {
      setTimeout(() => selectors.manualContent.focus(), 0);
    }
  }

  function refreshEditPanel() {
    if (!state.editingSectionId) {
      return;
    }
    const meta = findSectionMeta(state.editingSectionId);
    if (!meta) {
      closeEditSection();
      return;
    }
    const chapterLabel = `Chapter ${meta.chapterIndex + 1}`;
    const sectionLabel = `Section ${meta.sectionIndex + 1}`;
    selectors.editSectionBadge.textContent = `${chapterLabel} · ${sectionLabel}`;
    selectors.editSectionContext.textContent = `${meta.chapter.title}: ${meta.section.title}`;
    selectors.manualContent.value = meta.section.content || "";
    selectors.editInstructions.value = meta.section.instructions || "";
    selectors.editDataSources.value = (meta.section.data_sources || []).join("\n");
  }

  function parseDataSources(value) {
    return value
      .split(/\n|,/)
      .map((item) => item.trim())
      .filter(Boolean);
  }

  function computeProgress(session) {
    const sections = session.chapters.flatMap((chapter) => chapter.sections);
    const completed = sections.filter(
      (section) => section.status === "complete"
    ).length;
    return { completed, total: sections.length };
  }

  function renderDrafting() {
    const { session } = state;
    const {
      draftingSection,
      draftingProgress,
      currentSectionPanel,
      currentSectionTitle,
      currentSectionGoals,
      draftingEmpty,
      sectionForm,
    } = selectors;

    if (!session || session.status === "outline_review" || session.status === "outline_pending") {
      draftingSection.classList.add("hidden");
      return;
    }

    draftingSection.classList.remove("hidden");

    const { completed, total } = computeProgress(session);
    draftingProgress.textContent = `${completed}/${total} sections drafted`;

    const nextSection = session.next_section;
    if (!nextSection || session.is_complete) {
      currentSectionPanel.classList.add("hidden");
      draftingEmpty.classList.remove("hidden");
      sectionForm.dataset.sectionId = "";
      return;
    }

    currentSectionPanel.classList.remove("hidden");
    draftingEmpty.classList.add("hidden");

    currentSectionTitle.textContent = `${nextSection.title}`;
    currentSectionGoals.textContent = nextSection.goals
      ? `Target outcomes: ${nextSection.goals}`
      : "No goals specified in outline.";
    sectionForm.dataset.sectionId = nextSection.id;
    sectionForm.reset();
  }

  function renderReport() {
    const { session } = state;
    const { reportOutput, reportContent } = selectors;
    if (!session) {
      reportOutput.classList.add("hidden");
      return;
    }

    reportOutput.classList.remove("hidden");
    reportContent.innerHTML = "";
    const escapeHtml = (text) =>
      text.replace(/[&<>"']/g, (char) => {
        switch (char) {
          case "&":
            return "&amp;";
          case "<":
            return "&lt;";
          case ">":
            return "&gt;";
          case '"':
            return "&quot;";
          case "'":
            return "&#39;";
          default:
            return char;
        }
      });

    session.chapters.forEach((chapter) => {
      const chapterEl = document.createElement("article");
      chapterEl.className = "chapter-block";
      const chapterTitle = document.createElement("h3");
      chapterTitle.textContent = chapter.title;
      chapterEl.appendChild(chapterTitle);
      if (chapter.summary) {
        const summary = document.createElement("p");
        summary.textContent = chapter.summary;
        chapterEl.appendChild(summary);
      }

      chapter.sections.forEach((section) => {
        const sectionBlock = document.createElement("div");
        sectionBlock.className = "section-block";
        const sectionTitle = document.createElement("h4");
        sectionTitle.textContent = section.title;
        sectionBlock.appendChild(sectionTitle);
        const body = document.createElement("div");
        body.className = "section-body";
        if (section.content) {
          const paragraphs = section.content.split(/\n{2,}/);
          body.innerHTML = paragraphs
            .map((paragraph) => {
              const lines = paragraph.split("\n");
              return `<p>${lines.map((line) => escapeHtml(line)).join("<br>")}</p>`;
            })
            .join("");
        } else {
          body.innerHTML = "<p><em>Not drafted yet.</em></p>";
        }
        sectionBlock.appendChild(body);

        const actions = document.createElement("div");
        actions.className = "section-actions";

        const editBtn = document.createElement("button");
        editBtn.type = "button";
        editBtn.className = "secondary small";
        editBtn.dataset.sectionId = String(section.id);
        editBtn.dataset.action = "edit-manual";
        editBtn.textContent = "Edit Manually";
        actions.appendChild(editBtn);

        const regenerateBtn = document.createElement("button");
        regenerateBtn.type = "button";
        regenerateBtn.className = "secondary small";
        regenerateBtn.dataset.sectionId = String(section.id);
        regenerateBtn.dataset.action = "regenerate";
        regenerateBtn.textContent = "Ask AI to Regenerate";
        actions.appendChild(regenerateBtn);

        sectionBlock.appendChild(actions);
        chapterEl.appendChild(sectionBlock);
      });

      reportContent.appendChild(chapterEl);
    });
  }

  function updateSession(sessionPayload) {
    const { source_feedback: sourceFeedback, ...session } = sessionPayload;
    state.session = session;
    selectors.sessionStatus.textContent = "";
    renderOutline();
    renderDrafting();
    renderReport();
    refreshEditPanel();
    if (Array.isArray(sourceFeedback) && sourceFeedback.length) {
      const failed = sourceFeedback.filter((item) => item.status !== "ok");
      if (failed.length) {
        const failedList = failed
          .map((item) => item.source || "source")
          .join(", ");
        showToast(
          `Some sources could not be retrieved: ${failedList}. The draft omits them.`,
          { isError: true }
        );
      }
    }
  }

  function syncOutlineFromDom() {
    if (!state.session) return;
    const draft = collectOutlineData();
    state.session.chapters = draft.chapters;
  }

  selectors.addChapter.addEventListener("click", () => {
    const { session } = state;
    if (!session) return;
    syncOutlineFromDom();
    const newChapterIndex = session.chapters.length + 1;
    session.chapters.push({
      title: `New Chapter ${newChapterIndex}`,
      summary: "",
      sections: [
        {
          title: "New Section",
          goals: "",
        },
      ],
    });
    renderOutline();
  });

  selectors.outlineContainer.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-action]");
    if (!button) return;
    const action = button.dataset.action;
    const { session } = state;
    if (!session) return;
    syncOutlineFromDom();

    const chapterEl = button.closest(".chapter-item");
    const chapterIndex = chapterEl
      ? Number.parseInt(chapterEl.dataset.chapterIndex, 10)
      : -1;
    if (Number.isNaN(chapterIndex) || chapterIndex < 0) {
      return;
    }

    if (action === "add-section") {
      const chapter = session.chapters[chapterIndex];
      chapter.sections = chapter.sections || [];
      chapter.sections.push({
        title: `New Section ${chapter.sections.length + 1}`,
        goals: "",
      });
      renderOutline();
      return;
    }

    if (action === "remove-chapter") {
      if (session.chapters.length === 1) {
        showToast("A report must keep at least one chapter.", { isError: true });
        return;
      }
      session.chapters.splice(chapterIndex, 1);
      renderOutline();
      return;
    }

    if (action === "remove-section") {
      const sectionEl = button.closest(".section-item");
      const sectionIndex = sectionEl
        ? Number.parseInt(sectionEl.dataset.sectionIndex, 10)
        : -1;
      if (Number.isNaN(sectionIndex) || sectionIndex < 0) {
        return;
      }
      const chapter = session.chapters[chapterIndex];
      if (!chapter.sections || chapter.sections.length <= 1) {
        showToast("Each chapter needs at least one section.", { isError: true });
        return;
      }
      chapter.sections.splice(sectionIndex, 1);
      renderOutline();
    }
  });

  selectors.sessionForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (state.isSaving) return;
    const formData = new FormData(event.currentTarget);
    const topic = formData.get("topic")?.toString().trim();
    const description = formData.get("description")?.toString().trim() || "";
    if (!topic) {
      showToast("Please provide a topic before generating an outline.", {
        isError: true,
      });
      return;
    }
    selectors.sessionStatus.textContent = "Generating outline…";
    state.isSaving = true;
    try {
      const session = await apiRequest("/api/sessions/", {
        method: "POST",
        body: JSON.stringify({ topic, description }),
      });
      updateSession(session);
      showToast("Outline generated successfully.");
    } catch (error) {
      showToast(error.message, { isError: true });
    } finally {
      selectors.sessionStatus.textContent = "";
      state.isSaving = false;
    }
  });

  selectors.saveOutline.addEventListener("click", async () => {
    const { session } = state;
    if (!session) return;
    const payload = collectOutlineData();
    if (!payload.chapters.length) {
      showToast("Add at least one chapter before saving.", { isError: true });
      return;
    }
    const missingSection = payload.chapters.some(
      (chapter) =>
        !chapter.title.trim() ||
        !chapter.sections.length ||
        chapter.sections.some((section) => !section.title.trim())
    );
    if (missingSection) {
      showToast(
        "Each chapter needs a title and at least one section with a title.",
        { isError: true }
      );
      return;
    }
    try {
      const updatedSession = await apiRequest(`/api/sessions/${session.id}/outline/`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      updateSession(updatedSession);
      showToast("Outline saved.");
    } catch (error) {
      showToast(error.message, { isError: true });
    }
  });

  selectors.startDrafting.addEventListener("click", async () => {
    const { session } = state;
    if (!session) return;
    try {
      const updatedSession = await apiRequest(`/api/sessions/${session.id}/start/`, {
        method: "POST",
      });
      updateSession(updatedSession);
      showToast("Drafting started. Fill in the first section.");
    } catch (error) {
      showToast(error.message, { isError: true });
    }
  });

  selectors.sectionForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const { session } = state;
    if (!session) return;
    const sectionId = selectors.sectionForm.dataset.sectionId;
    if (!sectionId) return;

    const formData = new FormData(event.currentTarget);
    const instructions = formData.get("instructions")?.toString() || "";
    const dataSourcesRaw = formData.get("data_sources")?.toString() || "";
    const dataSources = dataSourcesRaw
      .split(/\n|,/)
      .map((item) => item.trim())
      .filter(Boolean);

    selectors.sectionForm.querySelector("button[type='submit']").disabled = true;
    selectors.sectionForm.querySelector("button[type='submit']").textContent =
      "Drafting…";

    try {
      const updatedSession = await apiRequest(
        `/api/sessions/${session.id}/sections/${sectionId}/draft/`,
        {
          method: "POST",
          body: JSON.stringify({ instructions, data_sources: dataSources }),
        }
      );
      updateSession(updatedSession);
      showToast("Section drafted.");
    } catch (error) {
      showToast(error.message, { isError: true });
    } finally {
      const button = selectors.sectionForm.querySelector("button[type='submit']");
      button.disabled = false;
      button.textContent = "Draft Section";
    }
  });

  selectors.copyReport.addEventListener("click", async () => {
    const { session } = state;
    if (!session) return;
    const reportText = session.chapters
      .map((chapter) => {
        const chapterContent = chapter.sections
          .map((section) => `### ${section.title}\n\n${section.content || ""}`)
          .join("\n\n");
        return `## ${chapter.title}\n\n${chapter.summary || ""}\n\n${chapterContent}`;
      })
      .join("\n\n");

    try {
      await navigator.clipboard.writeText(reportText);
      showToast("Report copied to clipboard.");
    } catch {
      showToast("Unable to copy report. Please copy manually.", { isError: true });
    }
  });

  selectors.downloadDocx.addEventListener("click", (event) => {
    event.preventDefault();
    const { session } = state;
    if (!session) return;
    const link = document.createElement("a");
    link.href = `/api/sessions/${session.id}/export/docx/`;
    link.setAttribute("download", "");
    link.style.display = "none";
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  });

  selectors.reportContent.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-action][data-section-id]");
    if (!button) return;
    event.preventDefault();
    const sectionId = Number.parseInt(button.dataset.sectionId, 10);
    if (Number.isNaN(sectionId)) return;

    if (!state.session) {
      showToast("Create a report before editing sections.", { isError: true });
      return;
    }

    if (button.dataset.action === "edit-manual") {
      openEditSection(sectionId, { focus: "manual" });
    } else if (button.dataset.action === "regenerate") {
      openEditSection(sectionId, { focus: "ai" });
    }
  });

  selectors.cancelEdit.addEventListener("click", (event) => {
    event.preventDefault();
    closeEditSection();
  });

  selectors.saveManualEdit.addEventListener("click", async (event) => {
    event.preventDefault();
    if (!state.session || !state.editingSectionId) return;
    const content = selectors.manualContent.value;
    selectors.saveManualEdit.disabled = true;
    selectors.saveManualEdit.textContent = "Saving…";
    try {
      const updatedSession = await apiRequest(
        `/api/sessions/${state.session.id}/sections/${state.editingSectionId}/`,
        {
          method: "PATCH",
          body: JSON.stringify({ content }),
        }
      );
      updateSession(updatedSession);
      showToast("Section updated.");
    } catch (error) {
      showToast(error.message, { isError: true });
    } finally {
      selectors.saveManualEdit.disabled = false;
      selectors.saveManualEdit.textContent = "Save Manual Changes";
    }
  });

  selectors.regenerateSection.addEventListener("click", async (event) => {
    event.preventDefault();
    if (!state.session || !state.editingSectionId) return;

    const instructions = selectors.editInstructions.value || "";
    const dataSources = parseDataSources(selectors.editDataSources.value || "");

    selectors.regenerateSection.disabled = true;
    selectors.regenerateSection.textContent = "Regenerating…";

    try {
      const updatedSession = await apiRequest(
        `/api/sessions/${state.session.id}/sections/${state.editingSectionId}/draft/`,
        {
          method: "POST",
          body: JSON.stringify({
            instructions,
            data_sources: dataSources,
          }),
        }
      );
      updateSession(updatedSession);
      showToast("Section regenerated with AI.");
    } catch (error) {
      showToast(error.message, { isError: true });
    } finally {
      selectors.regenerateSection.disabled = false;
      selectors.regenerateSection.textContent = "Regenerate with AI";
    }
  });
})();
