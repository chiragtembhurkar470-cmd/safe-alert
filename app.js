(() => {
  const $ = (s, root=document) => root.querySelector(s);
  const $$ = (s, root=document) => [...root.querySelectorAll(s)];

  function setNetwork() {
    const el = $("#network-text");
    if (el) el.textContent = navigator.onLine ? "System online" : "Offline mode";
  }
  window.addEventListener("online", setNetwork);
  window.addEventListener("offline", setNetwork);
  setNetwork();

  // Auto-hide flash messages.
  setTimeout(() => $$(".toast").forEach(x => x.remove()), 4200);

  // Contact deletion
  $$(".delete-contact").forEach(btn => {
    btn.addEventListener("click", async () => {
      if (!confirm("Remove this emergency contact?")) return;
      const id = btn.dataset.id;
      const res = await fetch(window.SAFEALERT.deleteContactBase + id, {method:"POST"});
      if (res.ok) $("#contact-" + id)?.remove();
    });
  });

  // SOS
  const sos = $("#sos-button");
  if (sos) {
    let activeAlert = null;
    let trackingTimer = null;

    const status = msg => { const el = $("#sos-status"); if (el) el.textContent = msg; };

    async function location() {
      if (!navigator.geolocation) return null;
      return new Promise(resolve => {
        navigator.geolocation.getCurrentPosition(
          p => resolve({latitude:p.coords.latitude, longitude:p.coords.longitude, accuracy:p.coords.accuracy}),
          () => resolve(null),
          {enableHighAccuracy:true, timeout:8000, maximumAge:0}
        );
      });
    }

    async function triggerSOS(reason="Manual SOS") {
      sos.disabled = true;
      status("Activating emergency alert…");

      const pos = await location();
      const payload = {
        latitude: pos?.latitude ?? null,
        longitude: pos?.longitude ?? null,
        accuracy: pos?.accuracy ?? null,
        message: reason
      };

      try {
        const res = await fetch(window.SAFEALERT.apiSos, {
          method:"POST",
          headers:{"Content-Type":"application/json"},
          body:JSON.stringify(payload)
        });
        const data = await res.json();
        if (!res.ok || !data.ok) throw new Error(data.error || "Unable to record SOS");

        activeAlert = data.alert_id;
        status(`SOS #${data.alert_id} • ${data.sms_sent || 0} SMS + ${data.voice_calls || 0} voice call(s) sent`);

        if (pos) {
          $("#location-status").textContent = `GPS: ${pos.latitude.toFixed(5)}, ${pos.longitude.toFixed(5)}`;
          $("#accuracy-status").textContent = `Accuracy ±${Math.round(pos.accuracy || 0)}m`;
          $("#map").innerHTML = `<div class="map-placeholder"><span>⌖</span><b>Current location captured</b><small>${pos.latitude.toFixed(5)}, ${pos.longitude.toFixed(5)}</small></div>`;
        } else {
          $("#location-status").textContent = "GPS permission not available";
        }

        if (trackingTimer) clearInterval(trackingTimer);
        trackingTimer = setInterval(async () => {
          if (!activeAlert) return;
          const p = await location();
          if (!p) return;
          await fetch(window.SAFEALERT.apiLocation, {
            method:"POST",
            headers:{"Content-Type":"application/json"},
            body:JSON.stringify({...p, alert_id:activeAlert})
          });
          $("#location-status").textContent = `Tracking: ${p.latitude.toFixed(5)}, ${p.longitude.toFixed(5)}`;
          $("#accuracy-status").textContent = `Updated ${new Date().toLocaleTimeString()}`;
        }, 10000);

        sos.classList.add("activated");
        setTimeout(() => { sos.disabled=false; }, 1800);
      } catch (e) {
        status(e.message);
        sos.disabled = false;
      }
    }

    sos.addEventListener("click", () => triggerSOS("Emergency SOS alert"));

    $$(".resolve-btn").forEach(btn => {
      btn.addEventListener("click", async () => {
        await fetch(window.SAFEALERT.resolveBase + btn.dataset.alert + "/resolve", {method:"POST"});
        location.reload();
      });
    });

    // Shake SOS
    const shakeBtn = $("#shake-toggle");
    let shakeOn = false;
    let lastShake = 0;
    if (shakeBtn) shakeBtn.addEventListener("click", async () => {
      shakeOn = !shakeOn;
      shakeBtn.classList.toggle("active", shakeOn);
      $("#tool-message").textContent = shakeOn ? "Shake detection enabled." : "Shake detection disabled.";
      if (shakeOn && typeof DeviceMotionEvent !== "undefined" && DeviceMotionEvent.requestPermission) {
        try { await DeviceMotionEvent.requestPermission(); } catch (_) {}
      }
    });
    window.addEventListener("devicemotion", e => {
      if (!shakeOn) return;
      const a = e.accelerationIncludingGravity;
      if (!a) return;
      const power = Math.sqrt((a.x||0)**2 + (a.y||0)**2 + (a.z||0)**2);
      if (power > 24 && Date.now()-lastShake > 8000) {
        lastShake = Date.now();
        triggerSOS("Shake SOS activated");
      }
    });

    // Voice SOS
    const voiceBtn = $("#voice-toggle");
    let voiceOn = false, recognition = null;
    voiceBtn?.addEventListener("click", () => {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) {
        $("#tool-message").textContent = "Voice recognition is not supported in this browser.";
        return;
      }
      voiceOn = !voiceOn;
      voiceBtn.classList.toggle("active", voiceOn);
      if (!voiceOn) {
        recognition?.stop();
        $("#tool-message").textContent = "Voice SOS disabled.";
        return;
      }
      recognition = new SR();
      recognition.lang = "en-US";
      recognition.continuous = true;
      recognition.onresult = e => {
        const text = e.results[e.results.length-1][0].transcript.toLowerCase();
        if (text.includes("help") || text.includes("sos") || text.includes("emergency")) {
          triggerSOS("Voice SOS activated");
        }
      };
      recognition.onend = () => { if (voiceOn) { try { recognition.start(); } catch(_){} } };
      recognition.start();
      $("#tool-message").textContent = "Listening for “help”, “SOS” or “emergency”.";
    });

    // Fake call
    $("#fake-call")?.addEventListener("click", () => {
      const overlay = document.createElement("div");
      overlay.style.cssText = "position:fixed;inset:0;z-index:100;background:rgba(4,7,15,.96);display:grid;place-items:center;padding:20px";
      overlay.innerHTML = `
        <div style="width:min(360px,100%);padding:35px;border:1px solid rgba(255,255,255,.1);background:#10172a;border-radius:28px;text-align:center;box-shadow:0 30px 90px #000">
          <div style="font-size:11px;color:#77829b;margin-bottom:18px">INCOMING CALL</div>
          <div style="width:80px;height:80px;border-radius:50%;background:#252e49;margin:auto;display:grid;place-items:center;font-size:28px">M</div>
          <h2 style="margin:16px 0 4px">Mom</h2><p style="color:#77829b;font-size:11px">Mobile · Incoming</p>
          <div style="display:flex;gap:10px;justify-content:center;margin-top:30px">
            <button id="fake-decline" style="border:0;border-radius:50%;width:55px;height:55px;background:#ef4960;color:white;font-size:20px">×</button>
            <button id="fake-answer" style="border:0;border-radius:50%;width:55px;height:55px;background:#38d996;color:#07101a;font-size:20px">✓</button>
          </div>
        </div>`;
      document.body.appendChild(overlay);
      $("#fake-decline", overlay).onclick = () => overlay.remove();
      $("#fake-answer", overlay).onclick = () => overlay.remove();
    });

    // Incident report
    $("#report-form")?.addEventListener("submit", async e => {
      e.preventDefault();
      const result = $("#report-result");
      result.textContent = "Submitting…";
      const pos = await location();
      const res = await fetch(window.SAFEALERT.apiReport, {
        method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({
          title:$("#report-title").value,
          category:$("#report-category").value,
          description:$("#report-description").value,
          latitude:pos?.latitude ?? null,
          longitude:pos?.longitude ?? null
        })
      });
      const data = await res.json();
      result.textContent = data.message || data.error || "Done.";
      if (data.ok) e.target.reset();
    });
  }
})();
