window.Dashboard = (function () {
  function drawTimeline(buckets) {
    var canvas = document.getElementById("timeline");
    var ctx = canvas.getContext("2d");
    var w = canvas.width, h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    var max = 1, total = 0;
    buckets.forEach(function (b) { max = Math.max(max, b.total); total += b.total; });
    var pad = 28, bw = (w - pad * 2) / Math.max(buckets.length, 1);
    ctx.strokeStyle = "#ccd4da";
    ctx.beginPath(); ctx.moveTo(pad, h - pad); ctx.lineTo(w - pad, h - pad); ctx.stroke();
    if (!total) {
      ctx.fillStyle = "#68727c";
      ctx.textAlign = "center";
      ctx.fillText("No data yet", w / 2, h / 2);
      return;
    }
    buckets.forEach(function (b, i) {
      var x = pad + i * bw;
      var th = (h - pad * 2) * b.total / max;
      var fh = (h - pad * 2) * b.flagged / max;
      ctx.fillStyle = "#93a4b5";
      ctx.fillRect(x + 1, h - pad - th, Math.max(1, bw - 3), th);
      ctx.fillStyle = "#d12b46";
      ctx.fillRect(x + 1, h - pad - fh, Math.max(1, bw - 3), fh);
    });
  }

  function post(url, body) {
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {})
    }).then(function (response) {
      return response.json().then(function (data) {
        if (!response.ok && data.ok !== false) throw new Error("Request failed.");
        return data;
      });
    });
  }

  function refreshStatus() {
    fetch("api/status").then(function (r) { return r.json(); }).then(function (s) {
      var select = document.getElementById("interfaceSelect");
      var previous = select.value;
      select.innerHTML = "";
      s.interfaces.forEach(function (iface) {
        var option = document.createElement("option");
        option.value = iface;
        option.textContent = iface;
        select.appendChild(option);
      });
      if (s.interfaces.indexOf(previous) >= 0) select.value = previous;
      else if (s.interfaces.indexOf(s.capture.iface) >= 0) select.value = s.capture.iface;

      var running = s.capture.running;
      var badge = document.getElementById("captureStatus");
      badge.textContent = running ? "RUNNING" : "STOPPED";
      badge.className = "status " + (running ? "running" : "stopped");
      document.getElementById("captureStart").disabled = running || !s.interfaces.length;
      document.getElementById("captureStop").disabled = !running;
      select.disabled = running;

      document.getElementById("mobileStatus").textContent =
        "mobile0: " + (s.mobile.iface_exists ? "ready" : "missing") +
        " | pipe: " + (s.mobile.fifo_exists ? "ok" : "missing") +
        " | injector: " + (s.mobile.injector_running ? "running" : "stopped");
      document.getElementById("injectStart").disabled =
        !s.mobile.iface_exists || !s.mobile.fifo_exists || s.mobile.injector_running;
      document.getElementById("injectStop").disabled = !s.mobile.injector_running;
    }).catch(function () {
      document.getElementById("actionMessage").textContent = "Could not read dashboard status.";
    });
  }

  function refreshData() {
    fetch("api/stats").then(function (r) { return r.json(); }).then(function (s) {
      document.getElementById("total").textContent = s.total;
      document.getElementById("flagged").textContent = s.flagged;
      document.getElementById("last60").textContent = s.last60_flagged_pct + "%";
      document.getElementById("overall").textContent = s.overall_flagged_pct + "%";
      document.getElementById("fpm").textContent = s.flows_per_minute;
      document.getElementById("banner").hidden = !s.banner;
      drawTimeline(s.timeline);
      document.getElementById("topRows").innerHTML = s.top_flagged.map(function (r) {
        return "<tr><td>" + r.ip + "</td><td>" + r.count + "</td></tr>";
      }).join("");
    });
    fetch("api/flows").then(function (r) { return r.json(); }).then(function (rows) {
      document.getElementById("flowRows").innerHTML = rows.length ? rows.map(function (r) {
        var date = new Date(r.timestamp * 1000).toLocaleTimeString();
        var cls = r.predicted_label ? " class=\"flagged\"" : "";
        var protocol = String(r.protocol);
        protocol = protocol === "6" ? "TCP" : (protocol === "17" ? "UDP" : protocol);
        return "<tr" + cls + "><td>" + date + "</td><td>" +
          r.src_ip + ":" + (r.src_port || "") + " &rarr; " +
          r.dst_ip + ":" + (r.dst_port || "") + "</td><td>" + protocol +
          "</td><td>" + (Number(r.vpn_probability) * 100).toFixed(1) + "%</td><td>" +
          (r.predicted_label ? "VPN" : "Not VPN") + "</td></tr>";
      }).join("") : "<tr><td colspan=\"5\">No data yet</td></tr>";
    });
  }

  function showResult(data) {
    document.getElementById("actionMessage").textContent = data.message;
    refreshStatus();
  }

  function runAction(url, body) {
    post(url, body).then(showResult).catch(function (error) {
      document.getElementById("actionMessage").textContent = error.message;
      refreshStatus();
    });
  }

  function bindActions() {
    document.getElementById("interfaceSelect").addEventListener("change", function (event) {
      runAction("api/interface", { iface: event.target.value });
    });
    document.getElementById("captureStart").addEventListener("click", function () {
      runAction("api/capture/start", { iface: document.getElementById("interfaceSelect").value });
    });
    document.getElementById("captureStop").addEventListener("click", function () {
      runAction("api/capture/stop");
    });
    document.getElementById("resetData").addEventListener("click", function () {
      if (window.confirm("Reset all flows?")) runAction("api/reset");
    });
    document.getElementById("mobileSetup").addEventListener("click", function () {
      runAction("api/mobile/setup");
    });
    document.getElementById("injectStart").addEventListener("click", function () {
      runAction("api/mobile/inject/start");
    });
    document.getElementById("injectStop").addEventListener("click", function () {
      runAction("api/mobile/inject/stop");
    });
    document.getElementById("mobileCheck").addEventListener("click", function () {
      post("api/mobile/check").then(function (data) {
        showResult(data);
        var output = document.getElementById("packetOutput");
        output.textContent = data.message.split("\n").slice(-10).join("\n");
        output.hidden = false;
      }).catch(function (error) {
        document.getElementById("actionMessage").textContent = error.message;
      });
    });
  }

  return {
    start: function (ms) {
      bindActions();
      refreshStatus();
      refreshData();
      setInterval(refreshStatus, 2000);
      setInterval(refreshData, ms);
    }
  };
})();
