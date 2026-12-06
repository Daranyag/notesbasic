const noteForm = document.getElementById("note-form");
const noteInput = document.getElementById("note-input");
const saveBtn = document.getElementById("save-btn");
const statusMsg = document.getElementById("status-msg");
const notesList = document.getElementById("notes-list");
const notesCount = document.getElementById("notes-count");

function setStatus(message, type = "") {
  statusMsg.textContent = message;
  statusMsg.className = type ? `status-msg ${type}` : "status-msg";
}

function updateCount(count) {
  notesCount.textContent = `${count} ${count === 1 ? "note" : "notes"}`;
}

function createNoteElement(note) {
  const item = document.createElement("article");
  item.className = "note-item";

  const header = document.createElement("div");
  header.className = "note-header";

  const dateEl = document.createElement("div");
  dateEl.className = "note-date";
  dateEl.textContent = `(${note.created_at})`;

  const actions = document.createElement("div");
  actions.className = "note-actions";

  const editBtn = document.createElement("button");
  editBtn.type = "button";
  editBtn.className = "btn-small btn-edit";
  editBtn.textContent = "Edit";

  const deleteBtn = document.createElement("button");
  deleteBtn.type = "button";
  deleteBtn.className = "btn-small btn-delete";
  deleteBtn.textContent = "Delete";

  actions.appendChild(editBtn);
  actions.appendChild(deleteBtn);
  header.appendChild(dateEl);
  header.appendChild(actions);

  const contentEl = document.createElement("p");
  contentEl.className = "note-content";
  contentEl.textContent = note.content;

  editBtn.addEventListener("click", () => {
    if (item.querySelector(".edit-box")) return;

    contentEl.style.display = "none";
    editBtn.disabled = true;

    const editBox = document.createElement("div");
    editBox.className = "edit-box";

    const textarea = document.createElement("textarea");
    textarea.rows = 3;
    textarea.value = note.content;

    const editActions = document.createElement("div");
    editActions.className = "note-actions";

    const saveEditBtn = document.createElement("button");
    saveEditBtn.type = "button";
    saveEditBtn.className = "btn-small";
    saveEditBtn.textContent = "Save";

    const cancelEditBtn = document.createElement("button");
    cancelEditBtn.type = "button";
    cancelEditBtn.className = "btn-small btn-edit";
    cancelEditBtn.textContent = "Cancel";

    cancelEditBtn.addEventListener("click", () => {
      editBox.remove();
      contentEl.style.display = "";
      editBtn.disabled = false;
    });

    saveEditBtn.addEventListener("click", async () => {
      const updatedContent = textarea.value.trim();
      if (!updatedContent) return;

      saveEditBtn.disabled = true;
      try {
        const res = await fetch(`/api/notes/${note.id}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ content: updatedContent }),
        });
        if (!res.ok) {
          const data = await res.json();
          throw new Error(data.error || "Failed to update note.");
        }
        await loadNotes();
      } catch (err) {
        setStatus(err.message, "error");
        saveEditBtn.disabled = false;
      }
    });

    editActions.appendChild(saveEditBtn);
    editActions.appendChild(cancelEditBtn);
    editBox.appendChild(textarea);
    editBox.appendChild(editActions);
    item.appendChild(editBox);
  });

  deleteBtn.addEventListener("click", async () => {
    deleteBtn.disabled = true;
    try {
      const res = await fetch(`/api/notes/${note.id}`, { method: "DELETE" });
      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.error || "Failed to delete note.");
      }
      await loadNotes();
    } catch (err) {
      setStatus(err.message, "error");
      deleteBtn.disabled = false;
    }
  });

  item.appendChild(header);
  item.appendChild(contentEl);
  return item;
}

async function loadNotes() {
  try {
    const res = await fetch("/api/notes");
    if (res.status === 401) {
      window.location.href = "/login";
      return;
    }
    const data = await res.json();

    if (!res.ok) {
      throw new Error(data.error || "Failed to load notes.");
    }

    notesList.innerHTML = "";
    updateCount(data.count);

    if (data.notes.length === 0) {
      notesList.innerHTML = '<p class="empty-state">No notes yet. Write your first note above!</p>';
      return;
    }

    data.notes.forEach((note) => {
      notesList.appendChild(createNoteElement(note));
    });
  } catch (err) {
    notesList.innerHTML = `<p class="empty-state">${err.message}</p>`;
  }
}

noteForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const content = noteInput.value.trim();

  if (!content) {
    setStatus("Please type a note before saving.", "error");
    return;
  }

  saveBtn.disabled = true;
  setStatus("Saving...");

  try {
    const res = await fetch("/api/notes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content }),
    });
    if (res.status === 401) {
      window.location.href = "/login";
      return;
    }
    const data = await res.json();

    if (!res.ok) {
      throw new Error(data.error || "Failed to save note.");
    }

    noteInput.value = "";
    setStatus("Note saved!", "success");
    await loadNotes();
  } catch (err) {
    setStatus(err.message, "error");
  } finally {
    saveBtn.disabled = false;
  }
});

loadNotes();
