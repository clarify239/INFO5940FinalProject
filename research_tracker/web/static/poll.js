(function () {
  var trackerId = window.trackerId;
  var status = window.trackerStatus;
  var timer = null;
  var seenProcessing = false;
  var elapsedStart = null;
  var steps = {
    indexing: "Indexing text",
    writing_card: "Writing card",
    comparing: "Comparing with your tracker",
    updating_tracker: "Updating tracker",
    saving: "Saving"
  };
  var fileInput = document.getElementById("pdf-file");
  var uploadButton = document.getElementById("upload-button");
  var statusLine = document.getElementById("status-line");
  var detailLine = document.getElementById("detail-line");
  var elapsedLine = document.getElementById("elapsed-line");
  var messageLine = document.getElementById("message-line");

  function formatElapsed() {
    var seconds = elapsedStart ? Math.floor((Date.now() - elapsedStart) / 1000) : 0;
    var minutes = Math.floor(seconds / 60);
    seconds = seconds % 60;
    elapsedLine.textContent = "Elapsed: " + minutes + " min " + seconds + " s · usually 6 to 11 minutes";
  }

  function showStatus(next) {
    if (next.state === "processing") {
      seenProcessing = true;
      if (!elapsedStart) elapsedStart = Date.now();
      uploadButton.disabled = true;
      statusLine.textContent = (next.original_filename || "Paper") + ": " + (steps[next.step] || "Working");
      detailLine.textContent = next.detail || "";
      formatElapsed();
    } else if (next.state === "failed") {
      uploadButton.disabled = false;
      clearInterval(timer);
      timer = null;
      statusLine.textContent = "";
      detailLine.textContent = "";
      elapsedLine.textContent = "";
      messageLine.textContent = next.error || "";
    } else if (next.state === "done") {
      if (seenProcessing) {
        clearInterval(timer);
        timer = null;
        window.location.href = "/#paper-" + next.paper_id;
        window.location.reload();
        seenProcessing = false;
      }
    } else {
      uploadButton.disabled = false;
    }
  }

  async function poll() {
    try {
      var response = await fetch("/api/trackers/" + trackerId + "/status");
      if (!response.ok) throw new Error("poll failed");
      var next = await response.json();
      if (messageLine.textContent.indexOf("Lost contact") === 0) messageLine.textContent = "";
      showStatus(next);
    } catch (error) {
      messageLine.textContent = "Lost contact with the app. Check that it is still running in the terminal.";
    }
  }

  uploadButton.addEventListener("click", async function () {
    if (!fileInput.files.length) {
      messageLine.textContent = "Choose a PDF file to upload.";
      return;
    }
    var form = new FormData();
    form.append("file", fileInput.files[0]);
    messageLine.textContent = "Checking PDF…";
    uploadButton.disabled = true;
    try {
      var response = await fetch("/api/trackers/" + trackerId + "/papers", {
        method: "POST",
        headers: {"X-Requested-With": "fetch"},
        body: form
      });
      var body = await response.json();
      if (!response.ok) {
        messageLine.textContent = body.error || "Upload failed.";
        uploadButton.disabled = false;
        return;
      }
      messageLine.textContent = "";
      showStatus(body);
      timer = setInterval(poll, 2000);
    } catch (error) {
      messageLine.textContent = "Lost contact with the app. Check that it is still running in the terminal.";
      uploadButton.disabled = false;
    }
  });

  if (status.state === "processing") {
    elapsedStart = Date.now();
    showStatus(status);
    timer = setInterval(poll, 2000);
  } else if (status.state === "failed") {
    showStatus(status);
  }
  setInterval(formatElapsed, 1000);
})();
