document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("code-form");
    const messagesContainer = document.getElementById("chat-messages");
    const codeInput = document.getElementById("code-input");
    const codeFile = document.getElementById("code-file");
    const languageSelect = document.getElementById("language");
    const sendBtn = document.getElementById("send-btn");
    const fileStatus = document.getElementById("file-status");

    function escapeHtml(value) {
        return value
            .replaceAll("&", "&amp;")
            .replaceAll("<", "&lt;")
            .replaceAll(">", "&gt;")
            .replaceAll('"', "&quot;")
            .replaceAll("'", "&#39;");
    }

    function addMessage(content, role = "assistant") {
        const article = document.createElement("article");
        article.className = `message ${role}`;

        const meta = document.createElement("p");
        meta.className = "message-meta";
        meta.textContent = role === "user" ? "You" : role === "error" ? "Error" : "Code Summarizer Assistant";

        const body = document.createElement("div");
        body.className = "message-body";

        if (role === "assistant") {
            body.innerHTML = `<pre>${escapeHtml(content)}</pre>`;
        } else {
            body.textContent = content;
        }

        article.appendChild(meta);
        article.appendChild(body);
        messagesContainer.appendChild(article);
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }

    function setLoading(isLoading) {
        sendBtn.disabled = isLoading;
        sendBtn.textContent = isLoading ? "Summarizing..." : "Summarize";
    }

    function autosizeInput() {
        codeInput.style.height = "auto";
        codeInput.style.height = `${Math.min(codeInput.scrollHeight, 340)}px`;
    }

    codeInput.addEventListener("input", autosizeInput);
    autosizeInput();

    codeFile.addEventListener("change", () => {
        if (codeFile.files.length > 0) {
            fileStatus.textContent = codeFile.files[0].name;
        } else {
            fileStatus.textContent = "No file selected";
        }
    });

    async function submitCodeAsJson(code, language) {
        const response = await fetch("/summarize", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                code,
                language,
                file_name: "pasted_code"
            })
        });

        return response.json();
    }

    async function submitFileAsFormData(file, language) {
        const formData = new FormData();
        formData.append("code_file", file);
        formData.append("language", language);

        const response = await fetch("/summarize", {
            method: "POST",
            headers: {
                "X-Requested-With": "XMLHttpRequest"
            },
            body: formData
        });

        return response.json();
    }

    form.addEventListener("submit", async (event) => {
        event.preventDefault();

        const code = codeInput.value.trim();
        const language = languageSelect.value;
        const file = codeFile.files[0];

        if (!file && !code) {
            addMessage("Please paste code or upload a file first.", "error");
            return;
        }

        if (file) {
            addMessage(`Uploaded file: ${file.name}`, "user");
        } else {
            const preview = code.length > 140 ? `${code.slice(0, 140)}...` : code;
            addMessage(`Analyze this code:\n${preview}`, "user");
        }

        setLoading(true);

        try {
            const data = file
                ? await submitFileAsFormData(file, language)
                : await submitCodeAsJson(code, language);

            if (data.error) {
                addMessage(data.error, "error");
            } else {
                addMessage(data.summary || "No summary returned.", "assistant");

                if (data.analysis_source) {
                    const sourceText = data.analysis_source === "gemini"
                        ? "Analysis source: Gemini API"
                        : data.analysis_source === "heuristic"
                            ? "Analysis source: Local heuristic fallback"
                            : "Analysis source: Input guidance";
                    addMessage(sourceText, "assistant");
                }

                if (data.analysis_source === "heuristic" && data.analysis_note) {
                    addMessage(`Fallback reason: ${data.analysis_note}`, "assistant");
                }

                codeInput.value = "";
                codeFile.value = "";
                fileStatus.textContent = "No file selected";
                autosizeInput();
            }
        } catch (error) {
            addMessage("Request failed. Please retry.", "error");
        } finally {
            setLoading(false);
        }
    });
});
